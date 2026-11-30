# Privacy risk khác security threat như thế nào?

> **Chương:** Bảo mật và quyền riêng tư  
> **Phạm vi học:** Phân biệt mối đe dọa an toàn thông tin, rủi ro bảo mật và rủi ro quyền riêng tư; áp dụng vào bảo vệ dữ liệu cá nhân xuyên suốt vòng đời, từ xác định mục đích, giảm thu thập, minh bạch và quyền chủ thể đến quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích chính xác sự khác nhau giữa **security threat**, **security risk** và **privacy risk**, kể cả trường hợp hệ thống không bị tấn công nhưng quyền riêng tư vẫn bị ảnh hưởng.
2. Phân tích cùng một luồng dữ liệu theo hai góc nhìn: tính bảo mật của hệ thống và tác động đối với con người.
3. Nhận biết những hành động xử lý dữ liệu có thể gây hại: thu thập quá mức, dùng sai mục đích, theo dõi, suy luận, chia sẻ, giữ lâu, từ chối quyền của chủ thể và tiết lộ trái phép.
4. Xây dựng kịch bản rủi ro quyền riêng tư, đánh giá khả năng và mức ảnh hưởng, sau đó chọn kiểm soát phù hợp.
5. Kết hợp **security threat modeling** với **Privacy by Design**, đánh giá tác động quyền riêng tư (PIA/DPIA) và các yêu cầu quản trị dữ liệu.

## 1. Một hệ thống an toàn vẫn có thể xâm phạm quyền riêng tư

Giả sử ứng dụng điểm danh nhân viên yêu cầu truy cập vị trí GPS liên tục. Mọi dữ liệu đều đi qua kết nối được mã hóa; nhân viên quản trị chỉ xem được dữ liệu trong phạm vi cấp quyền; không ai xâm nhập hệ thống. Tuy nhiên, ứng dụng lưu lịch sử vị trí chính xác từng phút trong hai năm và quản lý dùng lịch sử đó để suy luận những nơi nhân viên đi ngoài giờ làm.

Hệ thống có thể đã ngăn chặn tốt nhiều **mối đe dọa bảo mật**, nhưng các câu hỏi về **quyền riêng tư** vẫn còn nguyên:

- Có thật sự cần giám sát vị trí liên tục để điểm danh?
- Người lao động được thông báo cụ thể về mục đích giám sát chưa?
- Việc theo dõi ngoài giờ làm có tương xứng với mục đích đã xác định không?
- Ai được quyền xem, dùng dữ liệu để ra quyết định gì, và giữ tới khi nào?
- Người bị ảnh hưởng có phương thức thực hiện các quyền tương ứng không?

**Điểm cốt lõi:** Bảo vệ dữ liệu khỏi truy cập trái phép chỉ giải quyết một phần vấn đề. Quyền riêng tư còn yêu cầu xem xét *liệu dữ liệu có nên được thu thập, sử dụng, suy luận, chia sẻ và lưu lại theo cách đó hay không*, kể cả khi người thao tác có đủ quyền kỹ thuật.

## 2. Ba khái niệm thường bị nhầm

### 2.1. Security threat — mối đe dọa an toàn thông tin

**Security threat** là tác nhân, sự kiện hoặc điều kiện **có khả năng gây ra sự cố bất lợi** đối với hệ thống, thông tin hoặc hoạt động. Mối đe dọa có thể có chủ ý (kẻ tấn công đánh cắp tài khoản, nhân viên lạm dụng đặc quyền) hoặc không có chủ ý (gửi nhầm tệp, lỗi cấu hình, mất điện, lỗi phần mềm).

Một mối đe dọa chưa chắc đã gây ra sự cố. Ví dụ, việc tin tặc muốn đánh cắp thông tin khách hàng là một mối đe dọa; khả năng thành công còn phụ thuộc điểm yếu, mức phơi nhiễm và các biện pháp bảo vệ.

Trong phân tích an toàn thông tin, cần phân biệt:

- **Asset (tài sản):** dữ liệu khách hàng, hệ thống xác thực, dịch vụ gửi vé.
- **Threat (mối đe dọa):** đánh cắp phiên đăng nhập, ransomware, lạm dụng quyền.
- **Vulnerability (điểm yếu):** không kiểm soát truy cập đối tượng, cấu hình kho lưu trữ công khai, khóa bí mật bị lộ.
- **Security risk (rủi ro an toàn thông tin):** khả năng và hậu quả của việc một mối đe dọa khai thác điều kiện hoặc điểm yếu, gây tác động bất lợi đến tài sản và hoạt động.

Ví dụ: **mối đe dọa** là người ngoài cố tải danh sách khách hàng; **điểm yếu** là API thiếu kiểm tra quyền theo chủ sở hữu; **kịch bản rủi ro** là người ngoài có thể đọc hàng nghìn bản ghi, gây tiết lộ dữ liệu và thiệt hại cho cá nhân cũng như tổ chức.

### 2.2. Privacy risk — rủi ro quyền riêng tư

**Privacy risk** là khả năng một hoạt động xử lý dữ liệu về con người gây ra vấn đề hoặc tác động bất lợi đối với họ, và mức độ nghiêm trọng của tác động đó. Cách diễn đạt này phù hợp với tư duy đánh giá rủi ro quyền riêng tư theo **hành động xử lý dữ liệu**: thu thập, liên kết, sử dụng, suy luận, lưu trữ, chuyển giao, tiết lộ hoặc xóa dữ liệu.

Các hậu quả có thể bao gồm:

- Mất quyền kiểm soát và không thể biết hoặc điều chỉnh việc xử lý thông tin của mình.
- Bị theo dõi hoặc suy ra hành vi, quan hệ, vị trí, tình trạng cá nhân ngoài kỳ vọng hợp lý.
- Bị kỳ thị, phân biệt đối xử, loại khỏi cơ hội hoặc bị đưa ra quyết định bất lợi từ dữ liệu không chính xác hay suy luận thiếu căn cứ.
- Bị quấy rối, lừa đảo, tổn hại danh tiếng, mất an toàn thể chất hoặc thiệt hại tài chính do thông tin bị lộ hay dùng sai.
- Chịu tác động từ việc dữ liệu tiếp tục tồn tại, bị chia sẻ hoặc tái sử dụng sau khi mục đích ban đầu đã kết thúc.

Rủi ro quyền riêng tư **không nhất thiết cần có kẻ tấn công, lỗ hổng kỹ thuật hoặc hành vi trái phép**. Chính luồng xử lý dự kiến của sản phẩm, dù đang hoạt động đúng thiết kế, cũng có thể là nguồn rủi ro.

### 2.3. Security risk khác security threat

Tên bài hỏi về *privacy risk* và *security threat* — hai thuật ngữ còn khác nhau ở **cấp độ khái niệm**:

- **Threat** mô tả *nguồn hoặc tình huống có thể gây sự cố*.
- **Risk** mô tả *khả năng xảy ra và tác động bất lợi* trong một bối cảnh cụ thể.

Vì vậy, khi đánh giá song song, cặp tương xứng hơn thường là **privacy risk và security risk**; còn **security threat** là một nguồn có thể góp phần tạo ra cả hai loại rủi ro.

Ví dụ một cuộc tấn công đánh cắp dữ liệu vừa là:

1. Security threat: tác nhân tấn công có khả năng truy cập trái phép.
2. Security risk: hệ thống có thể mất tính bí mật, kéo theo gián đoạn hoặc thiệt hại.
3. Privacy risk: người bị lộ dữ liệu có thể bị giả mạo danh tính, theo dõi hoặc quấy rối.

**Không phải mọi security threat đều kéo theo privacy risk**: tấn công làm một máy chủ chứa dữ liệu công khai ngừng phục vụ có thể gây rủi ro vận hành đáng kể nhưng không nhất thiết gây tác động về dữ liệu cá nhân. Và **không phải mọi privacy risk đều bắt nguồn từ security threat**: việc yêu cầu ngày sinh khi chỉ cần gửi hóa đơn là một ví dụ.

## 3. So sánh theo câu hỏi, đối tượng và kết quả

| Góc nhìn | Security threat / security risk | Privacy risk |
| --- | --- | --- |
| Câu hỏi đầu tiên | **Điều gì có thể làm hỏng, gián đoạn hoặc làm lộ hệ thống/dữ liệu?** | **Việc xử lý dữ liệu có thể ảnh hưởng xấu tới con người như thế nào?** |
| Đối tượng cần bảo vệ | Tài sản, hệ thống, thông tin, tính liên tục của dịch vụ | Cá nhân và các quyền, lợi ích, kỳ vọng hợp lý liên quan đến thông tin về họ |
| Điểm khởi đầu | Tài sản, bề mặt tấn công, tác nhân/sự kiện, điểm yếu | Chủ thể dữ liệu, mục đích, hoạt động xử lý, ngữ cảnh, mối quan hệ quyền lực |
| Tác nhân có chủ ý | Có thể có, nhưng không bắt buộc | Không bắt buộc; quy trình hợp lệ vẫn có thể gây hại |
| Hành động gây rủi ro | Khai thác lỗ hổng, truy cập trái phép, phá hoại, thất thoát | Thu thập quá mức, dùng sai mục đích, liên kết và suy luận, chia sẻ, lưu giữ quá lâu, thiếu minh bạch, không thực hiện quyền, cả truy cập trái phép |
| Thuộc tính thường đánh giá | Confidentiality, Integrity, Availability (CIA) và tác động hoạt động | Khả năng kiểm soát, minh bạch, tự chủ, công bằng, giới hạn mục đích, rủi ro tái nhận diện và tác động đến cá nhân |
| Hậu quả | Lộ dữ liệu, mất dữ liệu, dịch vụ bị gián đoạn, thiệt hại hoạt động | Mất quyền kiểm soát, giám sát không mong muốn, kỳ thị, thiệt hại tài chính/tinh thần/thể chất, ảnh hưởng cơ hội |
| Công cụ điển hình | Threat modeling, phân tích bề mặt tấn công, kiểm thử bảo mật, quản lý lỗ hổng | Bản đồ dữ liệu, phân tích mục đích, privacy threat modeling, PIA/DPIA, kiểm thử khả năng thực hiện quyền |
| Biện pháp chủ đạo | Kiểm soát truy cập, xác thực, mã hóa, vá lỗi, giám sát, khôi phục | Giảm thu thập, hạn chế sử dụng/chia sẻ, bảo vệ mặc định, thông báo và lựa chọn phù hợp, giới hạn lưu giữ, thực thi quyền |
| Điều kiện thành công | Hệ thống chống chịu và phát hiện/ứng phó sự cố theo mức chấp nhận | Hoạt động xử lý cần thiết, tương xứng, dễ hiểu, có kiểm soát và tác động đối với chủ thể ở mức chấp nhận được |

Ba thành phần **CIA** rất quan trọng đối với quyền riêng tư, đặc biệt là *Confidentiality*; nhưng CIA không tự trả lời “có nên thu thập dữ liệu này không?” hoặc “người dùng có hiểu và kiểm soát mục đích xử lý không?”.

### 3.1. Khác nhau ở người chịu tác động

Một báo cáo security risk có thể nhấn mạnh thời gian dịch vụ ngừng hoạt động, chi phí ứng phó, mất doanh thu và nghĩa vụ với khách hàng. Đánh giá privacy risk cần **đặt cá nhân vào trung tâm**: ai có thể bị ảnh hưởng, bị ảnh hưởng trong tình huống nào, khó tránh hậu quả đến đâu, có thể khắc phục hay không, và nhóm dễ bị tổn thương có chịu tác động lớn hơn không.

Tác động với tổ chức vẫn quan trọng, nhưng chỉ tính thiệt hại danh tiếng hoặc tiền phạt của tổ chức không thể thay thế việc đánh giá hậu quả lên chủ thể dữ liệu.

### 3.2. Khác nhau ở giới hạn của giải pháp

Giả sử dữ liệu vị trí được mã hóa hoàn hảo và chỉ nhóm nhân sự được phân quyền mới truy cập. Mã hóa và phân quyền làm giảm rủi ro truy cập trái phép. Chúng **không** giải quyết câu hỏi vì sao tổ chức phải lưu vị trí chi tiết mọi giờ trong ngày. Giải pháp quyền riêng tư có thể phải là **không thu thập vị trí liên tục**, giới hạn điểm danh tại thời điểm cần thiết, rút ngắn thời gian lưu hoặc dùng một tín hiệu xác nhận không tiết lộ lịch sử di chuyển.

## 4. Phân tích một luồng dữ liệu dưới hai góc nhìn

**Bài toán:** Ứng dụng giao đồ ăn thu thập vị trí để tìm tài xế và hiển thị tiến độ giao. Ngoài luồng giao hàng, nhóm sản phẩm muốn gửi lịch sử vị trí cho nền tảng phân tích để suy luận nơi ở, nơi làm việc và thời gian đi lại của khách.

```mermaid
flowchart LR
    U[Khách hàng] -->|Địa chỉ giao hàng / vị trí khi đặt món| APP[Ứng dụng]
    APP --> API[API đơn hàng]
    API --> DB[(Cơ sở dữ liệu đơn hàng)]
    API -->|Điểm nhận và giao cần thiết| DRIVER[Hệ thống giao nhận]
    API -.->|Luồng đề xuất: lịch sử vị trí| ANALYTICS[Nền tảng phân tích]
    ANALYTICS -.->|Suy luận nơi ở / đi làm| PROFILE[Hồ sơ hành vi]
    HACKER[Tác nhân tấn công] -.->|Thử truy cập trái phép| API
```

**Luồng nét liền** phục vụ giao hàng; **luồng nét đứt đến phân tích** là đề xuất cần đánh giá mục đích, mức cần thiết và tác động riêng tư; **luồng nét đứt của kẻ tấn công** minh họa một nguồn security threat.

| Tình huống | Phân tích security | Phân tích privacy |
| --- | --- | --- |
| API có lỗi kiểm soát quyền cho phép xem đơn hàng của người khác | Mối đe dọa khai thác lỗi truy cập; nguy cơ mất tính bí mật | Người bị lộ địa chỉ có thể bị theo dõi, quấy rối hoặc bị suy ra thời gian có mặt ở nhà |
| Nền tảng phân tích nhận lịch sử GPS đúng theo cấu hình được duyệt | Có thể không có sự cố xâm nhập hay vi phạm CIA | Rủi ro theo dõi và suy luận thói quen nếu không cần thiết/tương xứng hoặc vượt mục đích được thông báo |
| Đối tác giao nhận chỉ nhận điểm giao trong khoảng thời gian thực hiện đơn | Cần bảo vệ API, tài khoản và đường truyền | Cần giới hạn trường, mục đích, người nhận và hạn lưu; đây có thể là cách xử lý phù hợp hơn |
| Lịch sử đơn hàng được giữ vô hạn “để phân tích sau” | Tạo thêm bề mặt dữ liệu nếu sự cố xảy ra | Rủi ro trực tiếp do lưu giữ quá mức, tái sử dụng hoặc kết hợp dữ liệu trong tương lai |

Trong thực tế, hai góc nhìn bổ sung cho nhau. Một hoạt động có thể có **nhiều rủi ro**, mỗi rủi ro cần một biện pháp khác nhau; không nên ép thành một nhãn duy nhất.

## 5. Những privacy risk không cần xảy ra tấn công

### 5.1. Thu thập quá mức (overcollection)

Ứng dụng gửi vé hội thảo yêu cầu số giấy tờ tùy thân, ngày sinh và địa chỉ nhà dù chỉ cần email để gửi mã vé. Máy chủ bảo mật tốt nhưng quy trình thu thập tạo thêm nguy cơ lộ dữ liệu về sau, gây khó chịu và hạn chế khả năng tham gia của người không muốn cung cấp thông tin.

**Kiểm soát:** gắn mỗi trường với mục đích cụ thể; bỏ trường không cần; dùng dữ liệu ít chi tiết hơn, chẳng hạn chỉ hỏi nhóm tuổi nếu thực sự cần phân loại độ tuổi.

### 5.2. Dùng lại ngoài mục đích ban đầu (secondary use)

Địa chỉ email được thu để gửi biên nhận nhưng sau đó được đẩy vào hệ thống quảng cáo hoặc chia sẻ với đối tác để tạo tệp khách hàng mà người dùng không được thông báo, không có cơ sở xử lý phù hợp.

**Kiểm soát:** quản lý dữ liệu theo mục đích, phân tách luồng giao dịch và tiếp thị, kiểm tra cơ sở xử lý, minh bạch và lựa chọn khi áp dụng; không mặc định dữ liệu thu hợp lệ cho mục đích A được dùng luôn cho mục đích B.

### 5.3. Theo dõi, liên kết và suy luận (tracking, linking, inference)

Một dịch vụ thu thập tọa độ, lịch sử tìm kiếm và thời gian sử dụng; kết hợp các nguồn để suy ra nơi làm việc, lịch trình hoặc đặc điểm nhạy cảm. Dữ liệu đầu vào có thể không chứa họ tên, nhưng việc ghép nguồn có thể vẫn liên hệ tới một người.

**Kiểm soát:** giảm độ chính xác và tần suất thu thập; tránh định danh dùng xuyên mục đích; chỉ xuất dữ liệu tổng hợp khi phù hợp; kiểm tra khả năng suy ra cá nhân hoặc tái nhận diện từ các tổ hợp dữ liệu.

### 5.4. Lựa chọn gây hiểu lầm và thiếu minh bạch

Biểu mẫu đăng ký có ô đồng ý nhận tiếp thị được tích sẵn, chính sách ẩn sau nhiều lớp điều hướng, hoặc tùy chọn từ chối khó tìm hơn chấp nhận.

**Kiểm soát:** thông báo dễ hiểu ngay thời điểm thu thập, chia mục đích rõ ràng; khi dùng căn cứ đồng ý, lựa chọn phải đáp ứng yêu cầu áp dụng về tính tự nguyện, cụ thể và chủ động; cung cấp cách thay đổi hoặc rút lại khi phù hợp.

### 5.5. Lưu giữ quá thời hạn cần thiết

Dữ liệu đơn hàng đã hoàn tất vẫn xuất hiện trong log, file xuất cho bộ phận hỗ trợ và bản sao kho phân tích sau nhiều năm. Không có sự cố xâm nhập nhưng dữ liệu có thể bị dùng thêm, liên kết hoặc tiếp tục bị tra cứu trong thời gian không cần thiết.

**Kiểm soát:** đặt hạn lưu theo từng mục đích và nghĩa vụ áp dụng; tổ chức xóa hoặc xử lý tiếp ở DB, log, cache, kho phân tích, hệ thống hỗ trợ và đối tác; có chính sách vòng đời bản sao lưu.

### 5.6. Không thực thi được quyền của chủ thể

Người dùng có thể yêu cầu xóa tài khoản, nhưng email vẫn tiếp tục được sử dụng trong một kho tiếp thị không có cơ chế đồng bộ yêu cầu. Hoặc người dùng yêu cầu sửa dữ liệu nhưng báo cáo quyết định tự động vẫn dùng giá trị cũ.

**Kiểm soát:** lập danh mục nơi dữ liệu tồn tại; thiết kế luồng tiếp nhận, xác minh, thực hiện và phản hồi; phân biệt dữ liệu phải giữ theo nghĩa vụ hợp lệ với dữ liệu đã hết mục đích; kiểm tra trạng thái trên từng hệ thống.

### 5.7. Phân biệt đối xử từ dữ liệu và suy luận

Hệ thống đánh giá khách hàng suy ra khả năng tài chính từ mã vùng hoặc hành vi truy cập, rồi dùng kết quả để hạn chế dịch vụ. Rủi ro có thể là bất công, sai lệch hoặc thiếu khả năng giải thích kể cả khi thuật toán chỉ đọc dữ liệu mà tổ chức đã có quyền truy cập.

**Kiểm soát:** xem xét tính cần thiết của suy luận, độ chính xác, tác động tới nhóm người, kiểm tra thiên lệch, cơ chế giải thích và xem xét lại quyết định khi phù hợp.

## 6. Khi một security threat biến thành privacy risk

Một sự cố an toàn thông tin trở thành rủi ro quyền riêng tư khi nó tác động tới thông tin hoặc lợi ích liên quan tới con người. Sự liên quan có thể đi qua nhiều bước:

```mermaid
flowchart TD
    A[Security threat: kẻ gian đánh cắp phiên đăng nhập] --> B[Điều kiện: API thiếu kiểm tra quyền từng hồ sơ]
    B --> C[Sự cố: đọc được địa chỉ và lịch sử đơn hàng]
    C --> D[Security impact: mất tính bí mật dữ liệu]
    C --> E[Privacy impact: lộ nơi ở và thói quen của khách]
    E --> F[Tác hại có thể xảy ra: quấy rối, giả mạo, mất an toàn]
    D --> G[Kiểm soát security: MFA, kiểm soát truy cập, giám sát]
    E --> H[Kiểm soát privacy: giảm lưu dữ liệu, giới hạn chi tiết, hạn lưu và xử lý quyền]
```

Trong ví dụ, MFA và kiểm tra truy cập làm giảm khả năng sự cố; tối thiểu hóa dữ liệu và rút ngắn lưu giữ làm giảm lượng thông tin có thể bị lộ, đồng thời hạn chế tác hại quyền riêng tư khi có sự cố.

**Lưu ý thuật ngữ:** Phát hiện một lỗ hổng không đồng nghĩa đã có sự cố; và một sự cố chưa đủ để khẳng định mọi cá nhân đều chịu hậu quả thực tế. Đánh giá cần mô tả rõ điều đã xảy ra, dữ liệu nào bị ảnh hưởng, đối tượng nào, khả năng gây hại và mức độ không chắc chắn.

## 7. Đánh giá theo hai mô hình bổ sung

### 7.1. Threat modeling cho an toàn thông tin

Đội ngũ có thể đi theo trình tự:

1. **Xác định tài sản** quan trọng, ranh giới tin cậy và điểm nhập/xuất dữ liệu.
2. **Vẽ kiến trúc/luồng**: client, API, cơ sở dữ liệu, hàng đợi, các dịch vụ ngoài.
3. **Liệt kê mối đe dọa**: giả mạo danh tính, thay đổi dữ liệu, từ chối trách nhiệm, tiết lộ thông tin, từ chối dịch vụ và nâng quyền. Đây là nhóm câu hỏi gợi ý theo mô hình **STRIDE**, không phải danh sách rủi ro quyền riêng tư đầy đủ.
4. **Tìm điểm yếu và đường khai thác**, đánh giá khả năng và tác động.
5. **Chọn kiểm soát** như xác thực, phân quyền, phân tách trách nhiệm, mã hóa, giới hạn tốc độ, log phù hợp và kiểm thử.
6. **Xác minh rủi ro còn lại** với người chịu trách nhiệm và cập nhật khi kiến trúc đổi.

Mô hình này phát hiện khá tốt câu hỏi: “Ai có thể truy cập trái phép địa chỉ khách hàng qua API?” Tuy nhiên, nó có thể bỏ sót: “Vì sao nhóm phân tích được phép thu địa chỉ chính xác của mọi khách hàng?”

### 7.2. Privacy risk modeling theo hành động xử lý dữ liệu

Đánh giá quyền riêng tư bắt đầu từ **con người và bối cảnh sử dụng dữ liệu**:

1. **Ai bị ảnh hưởng?** Khách hàng, nhân viên, trẻ em, người liên quan gián tiếp hoặc nhóm có quan hệ quyền lực bất cân xứng?
2. **Dữ liệu nào tồn tại?** Dữ liệu nhập trực tiếp, định danh kỹ thuật, dữ liệu quan sát, thông tin suy luận, dữ liệu ghép nối từ đối tác?
3. **Hành động nào được thực hiện?** Thu thập, tạo hồ sơ, phân loại, dùng lại, tiết lộ, chuyển giao, lưu giữ, sửa hoặc xóa?
4. **Mục đích và ngữ cảnh là gì?** Người dùng có thể dự đoán điều đó không? Có cơ sở xử lý phù hợp? Có lựa chọn ít xâm lấn hơn?
5. **Vì sao hành động có thể thành vấn đề?** Thiếu minh bạch, vượt mục đích, dữ liệu không chính xác, khả năng suy luận nhạy cảm, chia sẻ quá rộng?
6. **Tác hại với ai, trong điều kiện nào?** Loại tác động, khả năng xảy ra, mức nghiêm trọng và khó khăn khi khắc phục?
7. **Giảm rủi ro ra sao?** Loại bỏ hoạt động không cần thiết, giảm trường, giảm độ chi tiết, hạn chế lưu/chia sẻ, tăng kiểm soát và đáp ứng quyền.

Các phương pháp như **LINDDUN** hỗ trợ đặt câu hỏi và phân loại mối đe dọa quyền riêng tư; **PIA/DPIA** giúp tổ chức đánh giá tác động có hệ thống. Chúng có thể phối hợp với security threat modeling nhưng cần bổ sung rõ **mục đích xử lý, khả năng kiểm soát của chủ thể và tác động tới con người**.

### 7.3. Bảng công việc đối chiếu

| Bước | Câu hỏi security | Câu hỏi privacy | Bằng chứng cần chuẩn bị |
| --- | --- | --- | --- |
| Khởi tạo | Hệ thống và tài sản trọng yếu là gì? | Mục đích gì, ai bị ảnh hưởng? | Mô tả chức năng, nhóm người dùng, mục đích xử lý |
| Bản đồ luồng | Dữ liệu đi qua ranh giới tin cậy nào? | Ai thu, dùng, suy luận, chia sẻ và lưu giữ? | Data flow map gồm cả SDK, log, cache và nhà cung cấp |
| Nhận diện vấn đề | Ai/cái gì có thể khai thác điểm yếu? | Hoạt động nào có thể vượt kỳ vọng hoặc gây hại ngay khi được phép? | Threat scenarios và problematic data actions |
| Đánh giá | Khả năng xảy ra và tác động với hệ thống? | Khả năng và mức ảnh hưởng đối với cá nhân? | Hồ sơ rủi ro kèm lý do và bất định |
| Xử lý | Chặn, phát hiện, ứng phó và khôi phục thế nào? | Có thể không thu thập, giảm dùng/chia sẻ, rút ngắn lưu, thực hiện quyền? | Quyết định thiết kế, kiểm soát, người sở hữu |
| Kiểm chứng | Pentest, kiểm tra quyền, giám sát, diễn tập? | Kiểm tra thông báo, lựa chọn, hạn lưu, xóa và yêu cầu chủ thể? | Kết quả thử nghiệm và bằng chứng thực thi |

## 8. Ước lượng mức privacy risk và ưu tiên xử lý

Một bản mô tả rủi ro tốt cần có **điều kiện → hành động xử lý → cá nhân bị ảnh hưởng → hậu quả dự kiến → kiểm soát → rủi ro còn lại**. Tránh chỉ ghi “rủi ro quyền riêng tư cao” mà không nói *vì sao*.

### 8.1. Khả năng và tác động

Không có một phép tính phù hợp cho mọi tổ chức. Nếu cần cách phân loại đơn giản để trao đổi, nhóm có thể dùng thang **1–5** cho hai chiều:

| Điểm | Khả năng xảy ra hành động gây vấn đề | Mức ảnh hưởng đối với chủ thể |
| --- | --- | --- |
| 1 | Rất khó xảy ra theo thiết kế và bằng chứng hiện có | Ảnh hưởng nhỏ, ngắn hạn, dễ khắc phục |
| 2 | Ít khả năng trong điều kiện vận hành thường gặp | Bất tiện có giới hạn, có thể khắc phục tương đối dễ |
| 3 | Có điều kiện thực tế khiến sự việc có thể xảy ra | Ảnh hưởng đáng kể đến kiểm soát, quyền lợi hoặc cuộc sống |
| 4 | Khả năng cao trong nhiều tình huống sử dụng | Ảnh hưởng nghiêm trọng, lan rộng hoặc khó khôi phục |
| 5 | Gần như chắc chắn xảy ra nếu giữ nguyên thiết kế | Ảnh hưởng rất nghiêm trọng, kéo dài hoặc không thể đảo ngược |

Đây là **thang minh họa để thảo luận**, không phải chuẩn pháp lý hoặc điểm số phổ quát. Có thể dùng ma trận mức ưu tiên dựa trên hai chiều, nhưng không nên để phép nhân số học che mất bối cảnh. Hành động thu thập quá mức có thể xảy ra với **mọi người dùng** nên có xác suất rất cao, dù hệ thống chưa có một vụ rò rỉ dữ liệu nào.

Đánh giá mức tác động cần xem xét:

- Loại thông tin: dữ liệu định danh, hành vi, vị trí, suy luận nhạy cảm hoặc dữ liệu về người dễ bị tổn thương.
- Độ chính xác, khả năng liên kết, phạm vi chia sẻ và số lượng người bị ảnh hưởng.
- Mối quan hệ quyền lực và khả năng từ chối hoặc rời bỏ dịch vụ thực tế.
- Khả năng sửa sai, rút lại thông tin, chấm dứt sử dụng và khắc phục hậu quả.
- Tác hại trực tiếp hoặc gián tiếp, trước mắt hay kéo dài.

**Rủi ro tuân thủ pháp luật** có liên quan nhưng không đồng nhất với privacy risk: một hành vi có thể vi phạm nghĩa vụ xử lý ngay cả khi chưa chứng minh thiệt hại thực tế; ngược lại, một hoạt động có cơ sở xử lý vẫn có thể đáng lo ngại và cần giảm tác động đối với cá nhân.

### 8.2. Sổ rủi ro mẫu

| Kịch bản | Nguồn/điều kiện | Tác động với cá nhân | Biện pháp ưu tiên | Bằng chứng kiểm chứng |
| --- | --- | --- | --- | --- |
| Thu GPS liên tục để tính phí giao hàng | Quyết định thiết kế, không cần kẻ tấn công | Suy ra sinh hoạt, địa điểm nhạy cảm | Thu vị trí tại thời điểm cần thiết; giảm độ chính xác và hạn lưu | Luồng request thực tế, cấu hình SDK, chính sách lưu |
| Lộ danh sách khách qua API | Lỗi phân quyền và người khai thác | Lộ thông tin liên hệ, rủi ro lừa đảo | Kiểm tra quyền theo đối tượng, logging phù hợp, kiểm thử; giảm dữ liệu xuất | Test truy cập chéo tài khoản, log, kiểm tra schema |
| Đối tác tiếp tục dùng email để quảng cáo | Chia sẻ vượt mục đích hoặc thiếu kiểm soát | Mất quyền kiểm soát, liên hệ ngoài mong muốn | Hạn chế mục đích và trường dữ liệu, kiểm soát bên nhận, thực thi quyền | Thỏa thuận và cấu hình tích hợp, thử rút lựa chọn |
| Giữ hồ sơ xóa tài khoản trong kho phân tích | Hệ thống không đồng bộ vòng đời dữ liệu | Dữ liệu tiếp tục bị dùng hoặc liên kết | Danh mục luồng dữ liệu, hạn lưu và xóa trên mọi kho | Chạy yêu cầu mẫu, xác nhận trạng thái từng kho |
| Quyết định sai từ dữ liệu lỗi | Dữ liệu cũ hoặc suy luận không chính xác | Bị từ chối quyền lợi/dịch vụ không hợp lý | Cơ chế sửa dữ liệu, rà soát suy luận và quyết định | Thử trường hợp dữ liệu sai và hành trình khiếu nại |

## 9. Chọn kiểm soát: security và privacy hỗ trợ nhau

| Kiểm soát | Giảm security risk như thế nào? | Giảm privacy risk như thế nào? |
| --- | --- | --- |
| Phân quyền và kiểm soát truy cập theo đối tượng | Chặn truy cập trái phép | Hạn chế người và mục đích có thể xem thông tin cá nhân |
| Mã hóa khi truyền/lưu | Hạn chế đọc trộm dữ liệu trên kênh/kho lưu | Giảm một số rủi ro tiết lộ, **không** thay thế giới hạn mục đích |
| Tối thiểu hóa dữ liệu | Thu hẹp dữ liệu có thể bị đánh cắp khi sự cố | Ngăn trực tiếp việc thu thập và tạo hồ sơ không cần thiết |
| Giảm độ chính xác và dùng dữ liệu tổng hợp | Giảm giá trị của dữ liệu bị lộ | Hạn chế suy ra hành vi/cá nhân ngoài mục đích |
| Thời hạn lưu giữ và xóa | Giảm lượng dữ liệu tồn tại trong vùng tấn công | Giảm việc xử lý kéo dài, chia sẻ và dùng lại dữ liệu |
| Thông báo minh bạch, lựa chọn phù hợp | Ít tác động trực tiếp đến lỗ hổng kỹ thuật | Giúp chủ thể hiểu và kiểm soát hoạt động xử lý theo quy định |
| Cơ chế quyền của chủ thể dữ liệu | Có thể yêu cầu xác minh và kiểm soát truy cập | Hỗ trợ truy cập, sửa, xóa, phản đối, rút đồng ý khi áp dụng |
| Hợp đồng và quản trị bên nhận | Hạn chế rủi ro bên thứ ba và chuỗi cung ứng | Giới hạn mục đích, dữ liệu, thời gian lưu và việc chia sẻ tiếp |
| Kiểm toán, ghi vết phù hợp | Phát hiện lạm dụng, hỗ trợ điều tra | Tạo bằng chứng giải trình, nhưng **log cũng phải được tối thiểu hóa** |

Đừng hiểu rằng chỉ cần thêm một công cụ bảo mật để giải quyết toàn bộ privacy risk. Nếu nguyên nhân là **thu thập hoặc xử lý không cần thiết**, giải pháp mạnh nhất thường là loại bỏ hành động đó hoặc chọn cách thực hiện chức năng với ít dữ liệu cá nhân hơn.

### Ví dụ kỹ thuật: bảo vệ API phân tích bằng cách giảm dữ liệu đầu vào

Giả sử mục tiêu duy nhất là đếm số lượt hoàn tất đơn theo thành phố. Một lời gọi phân tích gửi cả email, địa chỉ giao hàng và tọa độ chính xác sẽ vượt quá nhu cầu này, ngay cả khi được mã hóa bằng TLS.

**Cách làm nên ưu tiên:** tạo sự kiện đã giới hạn trường, có kiểm tra ở nơi phát sinh:

```ts
type OrderCompletedAnalytics = {
  event: "order_completed";
  cityCode: string;
  completedDay: string;  // YYYY-MM-DD
};

function buildAnalyticsEvent(order: {
  deliveryCityCode: string;
  completedAt: Date;
  email: string;
  deliveryAddress: string;
  latitude: number;
  longitude: number;
}): OrderCompletedAnalytics {
  return {
    event: "order_completed",
    cityCode: order.deliveryCityCode,
    completedDay: order.completedAt.toISOString().slice(0, 10),
  };
}
```

Ví dụ minh họa **allowlist trường dữ liệu**; không truyền email, địa chỉ hay tọa độ vào sự kiện phân tích. Trong triển khai thật, mã thành phố, dấu thời gian và dữ liệu tổng hợp vẫn cần được xem xét trong bối cảnh tập dữ liệu nhỏ, khả năng ghép nối, hạn lưu và quyền truy cập. Tránh ghi nguyên đối tượng `order` vào log “để debug”.

## 10. Gắn privacy risk vào toàn bộ vòng đời dữ liệu

Privacy risk có thể phát sinh dù chưa có sự cố bảo mật. Một kiểm soát chỉ ở tầng API sẽ bỏ sót nguy cơ tại các giai đoạn khác:

| Giai đoạn | Câu hỏi privacy risk | Ví dụ biện pháp |
| --- | --- | --- |
| **Xác định mục đích** | Có mục đích cụ thể, cơ sở xử lý phù hợp và nhu cầu thật không? | Loại trường “có thể dùng sau”, mô tả rõ các mục đích độc lập |
| **Thu thập** | Dữ liệu có quá chi tiết, liên tục hoặc được thu thập âm thầm không? | Quyền riêng tư theo mặc định, giới hạn trường và thời điểm xin quyền |
| **Sử dụng** | Dữ liệu có bị dùng lại, kết hợp hoặc suy luận ngoài phạm vi dự kiến không? | Phân tách mục đích, giới hạn truy vấn, đánh giá tính tương xứng |
| **Minh bạch và quyền** | Người dùng có hiểu và kiểm soát được những hành động liên quan không? | Thông báo theo ngữ cảnh, kênh yêu cầu quyền, quy trình phản hồi |
| **Chia sẻ** | Đối tác nhận dữ liệu gì, làm gì và chia sẻ tiếp cho ai? | Đánh giá đối tác, hợp đồng, giới hạn trường, cấu hình SDK |
| **Lưu giữ** | Dữ liệu có còn cần cho mục đích hoặc nghĩa vụ lưu trữ hợp lệ không? | Hạn lưu có chủ sở hữu, xóa định kỳ, cơ chế ngoại lệ được quản lý |
| **Xóa/kết thúc** | Có bản sao trong log, cache, backup, kho phân tích, đối tác không? | Sơ đồ luồng dữ liệu, quy trình xóa đồng bộ và kiểm tra bằng chứng |

Ví dụ: xóa email khỏi database giao dịch nhưng vẫn giữ trong hàng đợi quảng cáo thì quyền riêng tư chưa được xử lý trọn vẹn. Khi có lý do hợp lệ để giữ một phần dữ liệu, phải giới hạn chính xác phạm vi, mục đích, thời gian và quyền truy cập thay vì tiếp tục sử dụng không hạn chế.

## 11. Tích hợp PIA/DPIA vào quá trình phát triển

**PIA (Privacy Impact Assessment)** là cách đánh giá có hệ thống tác động của hoạt động xử lý tới quyền riêng tư. **DPIA (Data Protection Impact Assessment)** thường dùng trong các khuôn khổ bảo vệ dữ liệu có yêu cầu đánh giá tác động cụ thể. Nghĩa vụ, điều kiện áp dụng và thủ tục chi tiết tùy luật và bối cảnh; bài này tập trung vào tư duy kỹ thuật và quản trị.

Thời điểm nên đánh giá sớm gồm:

- Thu thập dữ liệu vị trí liên tục, dữ liệu có tính nhạy cảm cao hoặc theo dõi hành vi quy mô lớn.
- Tạo hồ sơ, liên kết nhiều nguồn dữ liệu hoặc triển khai mô hình suy luận có thể ảnh hưởng đáng kể tới cá nhân.
- Thêm bên nhận dữ liệu, thay đổi quốc gia/khu vực xử lý hoặc đưa SDK theo dõi mới vào ứng dụng.
- Mở rộng mục đích, lưu giữ lâu hơn hoặc thay đổi cách thực thi quyền của chủ thể.

### Quy trình phối hợp security và privacy

1. **Mô tả mục đích và bản đồ dữ liệu:** xác định ai bị ảnh hưởng, trường nào, hệ thống và bên nhận nào; bổ sung nguồn như log, backup, SDK.
2. **Chạy threat modeling security:** rà soát ranh giới tin cậy, tấn công, truy cập trái phép, khả năng gián đoạn, kiểm soát hiện tại.
3. **Chạy đánh giá privacy:** rà soát từng hành động xử lý, cơ sở, cần thiết/tương xứng, minh bạch, quyền chủ thể và tác hại tiềm năng.
4. **Chọn biện pháp:** trước tiên xem có thể bỏ, giảm hoặc thay đổi luồng xử lý không; sau đó bổ sung bảo mật và kiểm soát vận hành.
5. **Đánh giá rủi ro còn lại:** ghi rõ người chịu trách nhiệm, lý do chấp nhận hoặc điều kiện phải sửa trước phát hành.
6. **Kiểm thử và giám sát:** kiểm tra kỹ thuật, giao diện quyền riêng tư, luồng xóa, đối tác, dữ liệu thực tế đi qua mạng; cập nhật khi tính năng thay đổi.

Một báo cáo tốt không chỉ nêu “đã mã hóa” hoặc “đã thông báo”. Nó phải cho thấy **vì sao hoạt động dữ liệu là cần thiết**, người dùng chịu tác động ra sao, đã giảm rủi ro như thế nào và còn những rủi ro nào cần quản lý.

## 12. Quy tắc phân loại nhanh khi gặp tình huống mới

```mermaid
flowchart TD
    START[Phát hiện vấn đề liên quan hệ thống hoặc dữ liệu] --> Q1{Có nguy cơ làm lộ, thay đổi, mất hoặc gián đoạn tài sản?}
    Q1 -->|Có| SEC[Đánh giá security threat và security risk]
    Q1 -->|Không thấy| Q2{Có hoạt động xử lý dữ liệu liên quan con người?}
    SEC --> Q2
    Q2 -->|Có| PRIV[Đánh giá privacy risk: mục đích, hành động, hậu quả với cá nhân]
    Q2 -->|Không| OTHER[Xem xét rủi ro vận hành hoặc loại rủi ro khác]
    PRIV --> DECIDE[Giảm dữ liệu, hạn chế mục đích, kiểm soát truy cập, quyền, lưu/xóa]
    SEC --> DECIDE
```

Đây là **quy tắc sàng lọc**, không thay thế điều tra, đánh giá chuyên môn hoặc nghĩa vụ pháp lý. Nhiều sự cố liên quan đồng thời cả hai nhánh. Câu hỏi “ai có quyền truy cập?” thuộc cả security và privacy; privacy đi thêm bước “người có quyền đó có nên được sử dụng dữ liệu vào mục đích này không?”.

## 13. Bài tập tình huống tự đánh giá

Hãy thử xác định tình huống nào là security threat, security risk, privacy risk hoặc có thể là cả hai:

| Tình huống | Nhận diện | Vì sao? |
| --- | --- | --- |
| 1. Tin tặc tìm cách đoán mật khẩu quản trị nhưng chưa đăng nhập được | **Security threat**; cần đánh giá **security risk** | Có tác nhân gây hại tiềm năng; chưa đủ thông tin để kết luận đã lộ dữ liệu hoặc tác động đến cá nhân |
| 2. Ứng dụng thu lịch sử vị trí chính xác 24/7 dù chỉ cần tính khoảng cách giao hàng một lần | **Privacy risk** | Chính thiết kế thu quá mức có thể tạo theo dõi và suy luận; không cần kẻ tấn công |
| 3. API thiếu kiểm soát quyền làm lộ tên, địa chỉ và đơn hàng của người khác | **Security risk và privacy risk** | Vừa có lỗi bảo vệ thông tin, vừa có nguy cơ gây hại trực tiếp tới cá nhân |
| 4. Máy chủ công khai nội dung không chứa dữ liệu cá nhân bị tấn công DDoS | **Security threat/risk**; privacy risk chưa được chứng minh | Tác động tới tính sẵn sàng, nhưng bối cảnh đã cho không mô tả hậu quả quyền riêng tư |
| 5. Bộ phận tiếp thị được phân quyền hợp lệ nhưng dùng email giao dịch để nhắm quảng cáo ngoài mục đích đã xác định | **Privacy risk** | Có quyền truy cập kỹ thuật không tự đồng nghĩa được dùng dữ liệu cho mọi mục đích |
| 6. Người dùng yêu cầu xóa hồ sơ; bản ghi chính được xóa nhưng dữ liệu vẫn trong kho phân tích lâu dài | **Privacy risk** | Thiếu quản lý vòng đời và thực thi quyền xuyên các hệ thống |
| 7. Nhân viên vô tình gửi danh sách khách hàng cho sai đối tác | **Security incident và privacy risk tiềm ẩn** | Có tiết lộ ngoài phạm vi; mức tác hại tùy loại dữ liệu, người nhận và cách xử lý tiếp |

### Câu hỏi vận dụng

**Bài toán:** Một trường học triển khai hệ thống điểm danh bằng camera. Dữ liệu hình ảnh được mã hóa và chỉ bộ phận quản trị truy cập. Nhà cung cấp đề xuất lưu mọi hình ảnh trong năm năm để “phát triển tính năng AI trong tương lai”.

Hãy trình bày: (a) hai security threat cần kiểm tra, (b) ít nhất ba privacy risk kể cả khi không có tấn công, (c) ba thay đổi thiết kế có thể giảm tác động và (d) bằng chứng cần thu thập trước khi triển khai.

**Gợi ý trả lời:**

- **Security:** kẻ tấn công khai thác tài khoản quản trị để xem ảnh; cấu hình kho lưu trữ sai gây rò rỉ. Cần kiểm tra xác thực, phân quyền theo vai trò, giám sát và kiểm thử cấu hình.
- **Privacy:** thu hình ảnh liên tục vượt mức cần thiết; dùng lại ảnh cho mục đích AI chưa được xác định; lưu quá lâu; rủi ro nhận diện và theo dõi trẻ em/người lao động; khó thực hiện xóa hoặc hạn chế xử lý.
- **Giảm thiểu:** cân nhắc cách điểm danh ít xâm lấn hơn (thẻ hoặc xác nhận tại lớp); nếu thực sự cần camera, chỉ xử lý thông tin tối thiểu và xóa ảnh sớm theo chính sách phù hợp; không mặc định dùng ảnh cho huấn luyện AI, đánh giá mục đích và cơ sở xử lý riêng trước khi thực hiện.
- **Bằng chứng:** mô tả mục đích, data flow map, đánh giá cần thiết/tương xứng, đánh giá tác động tới từng nhóm người, chính sách lưu giữ/xóa, phương án thực thi quyền, hợp đồng/cấu hình nhà cung cấp và kết quả kiểm thử an toàn.

## 14. Checklist cho kỹ sư và người ra quyết định

- [ ] Phân biệt rõ **threat** (nguồn/sự kiện có thể gây hại) và **risk** (khả năng, mức tác động và bối cảnh).
- [ ] Security threat modeling đã xét tài sản, điểm yếu, người tấn công/sự cố và kiểm soát CIA.
- [ ] Privacy risk modeling đã xét người bị ảnh hưởng, mục đích, dữ liệu, hành động xử lý, hậu quả và nhu cầu thực tế.
- [ ] Dữ liệu không cần thiết hoặc quá chi tiết đã được loại bỏ hoặc giảm xuống mức đủ dùng.
- [ ] Đã kiểm tra thông báo, cơ sở xử lý, giới hạn sử dụng và lựa chọn có ý nghĩa khi áp dụng.
- [ ] Đã xem xét các suy luận, liên kết dữ liệu, phân loại và quyết định dựa trên dữ liệu, không chỉ việc truy cập trái phép.
- [ ] Đã kiểm soát luồng tới nhà cung cấp và các hệ thống phụ, gồm log, SDK, cache, phân tích, sao lưu.
- [ ] Có thời hạn lưu theo mục đích và cơ chế xóa/ngoại lệ phù hợp; quyền của chủ thể có thể được thực thi.
- [ ] Rủi ro với cá nhân được mô tả riêng với tác động tài chính hoặc vận hành đối với tổ chức.
- [ ] Đã quyết định có cần PIA/DPIA, biện pháp bổ sung hoặc thủ tục tương ứng với bối cảnh pháp lý.
- [ ] Kiểm thử kỹ thuật **và** kiểm thử hành trình quyền riêng tư đã cung cấp bằng chứng cho thiết kế.

## 15. Những điều cần ghi nhớ

1. **Security threat** là nguồn hoặc tình huống có thể gây sự cố bảo mật; **security risk** là khả năng và hậu quả an toàn thông tin trong bối cảnh cụ thể.
2. **Privacy risk** là khả năng và mức tác động bất lợi của các hoạt động xử lý dữ liệu lên con người. Nó có thể xảy ra **dù hệ thống hoạt động đúng thiết kế, không bị tấn công và dữ liệu không bị lộ**.
3. Hai loại phân tích bổ sung cho nhau: một cuộc tấn công có thể gây hại cả hệ thống và cá nhân, nhưng các câu hỏi về mục đích, tối thiểu hóa, minh bạch, lưu giữ, chia sẻ và quyền chủ thể không thể được giải quyết chỉ bằng mã hóa và tường lửa.
4. **Privacy by Design** yêu cầu xem xét rủi ro từ lúc xác định mục đích, lựa chọn cách ít xâm lấn hơn và kiểm chứng việc thực hiện xuyên toàn bộ vòng đời dữ liệu.

> **Câu hỏi nền tảng khi thiết kế:** “Dữ liệu này có được bảo vệ khỏi truy cập trái phép không?” là cần thiết. “Chúng ta có thực sự cần xử lý dữ liệu này theo cách này, và điều gì có thể xảy ra với người liên quan?” mới hoàn thành bức tranh quyền riêng tư.
