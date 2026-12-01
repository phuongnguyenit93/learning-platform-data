# Confidentiality impact: đánh giá tác động khi mất tính bí mật của dữ liệu

## 1. Confidentiality impact là gì?

Trong chương **Tác động bảo mật**, **confidentiality impact** là mức độ hậu quả có thể phát sinh nếu thông tin bị **tiết lộ, quan sát, truy cập hoặc sử dụng bởi người/hệ thống không được phép**. Đối tượng bị ảnh hưởng có thể là cá nhân có dữ liệu liên quan, tổ chức quản lý dữ liệu, khách hàng, đối tác hoặc cả những bên bị ảnh hưởng gián tiếp.

Ví dụ, việc công khai một bài hướng dẫn sản phẩm đã được phê duyệt thường không tạo tác động đáng kể về **tính bí mật**. Ngược lại, việc lộ địa chỉ giao nhận cùng số điện thoại có thể ảnh hưởng quyền riêng tư và an toàn của người nhận; lộ token còn hiệu lực có thể tạo điều kiện cho bên không được phép truy cập các hệ thống hoặc dữ liệu khác.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, đánh giá confidentiality impact giúp xác định mức phân loại phù hợp, ưu tiên bảo vệ dữ liệu quan trọng, giới hạn thu thập và chia sẻ, áp dụng masking, xây retention, xóa và kiểm soát log, bản sao, backup, dữ liệu kiểm thử trong toàn bộ vòng đời.

> **Trọng tâm:** câu hỏi đánh giá không phải “Dữ liệu đã được mã hóa chưa?” mà là **“Nếu nội dung này đến được người không có quyền, tác động sẽ như thế nào, với ai và vì sao?”**. Mã hóa và phân quyền là biện pháp giảm rủi ro; mức tác động cần được đánh giá trên kịch bản tiết lộ đã xác định.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt tính bí mật với tính toàn vẹn, tính sẵn sàng, xác suất sự cố và rủi ro tổng thể.
2. Xây kịch bản lộ lọt dữ liệu có ranh giới, bên nhận và hậu quả cụ thể.
3. Đánh giá các yếu tố làm tăng/giảm confidentiality impact, nhất là định danh, quy mô, tổ hợp, ngữ cảnh và khả năng khai thác.
4. Chuyển kết quả đánh giá thành nhãn phân loại, quy tắc tối thiểu hóa và các control tại điểm xử lý.
5. Tạo hồ sơ đánh giá có căn cứ, người chịu trách nhiệm và bằng chứng kiểm tra.

## 2. Confidentiality trong bộ ba CIA và sự khác biệt với risk

Trong mô hình **CIA**, ba thuộc tính bảo vệ thông tin có ý nghĩa khác nhau:

| Thuộc tính | Điều gì bị ảnh hưởng? | Ví dụ |
| --- | --- | --- |
| **Confidentiality – tính bí mật** | Thông tin bị xem hoặc tiết lộ cho bên không được phép. | Tệp CSV có danh sách khách hàng được gửi nhầm ra ngoài. |
| **Integrity – tính toàn vẹn** | Thông tin bị sửa, làm sai hoặc mất tính đáng tin cậy. | Địa chỉ giao hàng bị sửa trái phép, gây giao sai. |
| **Availability – tính sẵn sàng** | Người/hệ thống hợp lệ không truy cập được khi cần. | Dịch vụ tra cứu đơn hàng ngừng hoạt động. |

Một sự cố có thể ảnh hưởng đồng thời nhiều thuộc tính. Chẳng hạn token bị lộ trước tiên là vấn đề tính bí mật, nhưng bên nhận trái phép có thể dùng token để sửa dữ liệu, ảnh hưởng tính toàn vẹn. Khi chấm điểm confidentiality impact, cần **tách rõ hậu quả của việc tiết lộ và các hệ quả phát sinh hợp lý từ sự tiết lộ**, tránh trộn tùy tiện mọi dạng thiệt hại.

### Impact không phải likelihood

- **Impact (tác động):** hậu quả **nếu** kịch bản tiết lộ xảy ra.
- **Likelihood (khả năng xảy ra):** kịch bản đó có thể xảy ra đến mức nào trong điều kiện đang xét.
- **Risk (rủi ro):** cách tổ chức kết hợp hậu quả, khả năng xảy ra và các yếu tố khác theo phương pháp quản trị rủi ro được lựa chọn.
- **Control effectiveness (hiệu quả kiểm soát):** mức độ biện pháp hiện có làm giảm xác suất, phạm vi tiếp cận hoặc hậu quả của sự cố.

Ví dụ, một kho chứa secret sản xuất có thể có **confidentiality impact rất cao** dù việc truy cập bị kiểm soát tốt làm likelihood thấp. Không nên hạ nhãn chỉ vì hiện tại đã có mã hóa; nếu sau này cấu hình sai hoặc khóa bị lộ thì hậu quả tiềm tàng vẫn cần được hiểu.

Một cách diễn đạt định tính trong bài:

~~~text
Kịch bản: 5.000 bản ghi giao nhận có tên, điện thoại và địa chỉ
          bị người ngoài tổ chức đọc được.

Impact:     Cao (giả định theo thang nội bộ), do ảnh hưởng riêng tư
            của nhiều người và có khả năng liên kết/khai thác.
Likelihood: Phải đánh giá riêng từ quyền, cấu hình, điểm xuất và đe dọa.
Risk:       Xác định theo phương pháp của tổ chức; không suy ra chỉ
            từ impact, và không tự động bằng nhãn phân loại.
~~~

## 3. Xác định kịch bản tiết lộ trước khi chấm tác động

Một đánh giá kiểu “bảng khách hàng: mức cao” thiếu thông tin về **điều gì đã bị lộ**. Cần mô tả tình huống đủ cụ thể:

1. **Tài sản nào?** Bảng, cột, tệp, bản sao lưu, log, message, dashboard hay dữ liệu dẫn xuất?
2. **Nội dung nào?** Các trường riêng lẻ, tổ hợp, định danh, secret, dữ liệu lịch sử hay số liệu tổng hợp?
3. **Độ rộng nào?** Một bản ghi, một nhóm, cả tập dữ liệu hay một cửa sổ thời gian?
4. **Người nhận là ai?** Người nội bộ không có nhiệm vụ, đối tác ngoài phạm vi, khách vãng lai hay công chúng?
5. **Điểm và kênh lộ nào?** API, liên kết công khai, file xuất, thiết bị, log, backup, test hoặc sai cấu hình?
6. **Khả năng liên kết thế nào?** Có nguồn khác giúp nhận diện, tái nhận diện hoặc khai thác dữ liệu không?
7. **Hậu quả cho bên nào?** Cá nhân, khách hàng, đối tác, tổ chức, hệ thống phụ thuộc?

**Phải ghi rõ giả định.** Việc một trường email được đọc bởi nhân viên hỗ trợ có nhiệm vụ khác với việc hàng triệu email bị tải về từ internet. Đánh giá cần xét đối tượng nhận và quy mô tiếp xúc, đồng thời giữ sự nhất quán với chính sách phân loại của tổ chức.

### Ví dụ hai kịch bản với cùng loại trường

| Kịch bản | Hậu quả cần đánh giá | Điểm khác nhau |
| --- | --- | --- |
| Một nhân viên hỗ trợ được phân công xem email của một đơn để trả lời yêu cầu hợp lệ. | Không phải sự cố mất tính bí mật **nếu** quyền và mục đích được đáp ứng. | Quyền truy cập hợp lệ, phạm vi rất hẹp. |
| Liên kết tải file CSV gồm email, điện thoại và địa chỉ của mọi khách hàng bị đặt công khai. | Có thể gây ảnh hưởng riêng tư, lạm dụng thông tin, chi phí xử lý sự cố và ảnh hưởng uy tín. | Người nhận không giới hạn, nhiều trường có thể liên kết, quy mô lớn. |

Việc dữ liệu “không phải mật khẩu” không tự chứng minh tác động thấp. Khả năng nhận diện lại và bối cảnh sử dụng có thể khiến các thông tin thông thường khi đứng riêng trở nên nhạy cảm khi kết hợp.

## 4. Nhóm hậu quả cần xem xét

Confidentiality impact không chỉ là thiệt hại tài chính trực tiếp. Một kịch bản tiết lộ có thể ảnh hưởng nhiều bên và nhiều dạng lợi ích.

| Bên/nhóm ảnh hưởng | Dạng tác động có thể xảy ra | Câu hỏi kiểm tra |
| --- | --- | --- |
| **Cá nhân** | Mất quyền riêng tư; bị nhắm mục tiêu lừa đảo, quấy rối, phân biệt đối xử, rủi ro an toàn cá nhân hoặc tổn thương danh tiếng. | Có thể nhận diện ai, suy ra thói quen, địa điểm, mối quan hệ hoặc thông tin riêng tư gì? |
| **Khách hàng/đối tác** | Lộ điều khoản, dữ liệu giao dịch, phương án kinh doanh hoặc thông tin được giao bảo mật. | Có nghĩa vụ bảo mật hoặc kỳ vọng chia sẻ giới hạn nào? |
| **Tổ chức** | Mất lợi thế cạnh tranh, gián đoạn khắc phục, chi phí điều tra/thông báo, mất uy tín và ảnh hưởng quan hệ kinh doanh. | Tài sản có giá trị chiến lược? Việc tiết lộ có làm lộ phương án hoặc bí mật kỹ thuật? |
| **Hệ thống liên quan** | Secret bị dùng để truy cập trái phép, dẫn tới khả năng lộ thêm tài sản. | Token có quyền gì, còn hiệu lực bao lâu, có khả năng leo thang phạm vi không? |
| **Nghĩa vụ và trách nhiệm** | Nguy cơ không đáp ứng nghĩa vụ hợp đồng, pháp luật hoặc yêu cầu quản trị; cần xử lý, rà soát, thông báo theo điều kiện áp dụng. | Có yêu cầu riêng về bảo mật và xử lý sự cố cho loại dữ liệu này không? |

Không phải mọi sự cố đều gây ra tất cả hậu quả trong bảng. Cần xác định **cơ chế tác động có lý do**, không gán tùy tiện thiệt hại nghiêm trọng cho một tập dữ liệu chỉ để nâng mức phân loại.

### Hậu quả trực tiếp và gián tiếp

Một địa chỉ bị lộ có thể tạo rủi ro riêng tư trực tiếp; nếu địa chỉ đi cùng lịch sử giao hàng và ghi chú có tính riêng tư, việc suy ra thói quen sinh hoạt có thể làm tăng hậu quả. Một token bị lộ có thể cho phép đọc dữ liệu rộng hơn; quyền được cấp và thời hạn hiệu lực phải được ghi rõ khi đánh giá.

Với các chuỗi hậu quả gián tiếp, nên mô tả **điều kiện cần thiết**: “Nếu token có quyền đọc toàn bộ dữ liệu X và chưa bị thu hồi, bên giữ token có thể truy cập X”. Không mặc định mọi secret bị lộ đều dẫn tới chiếm quyền quản trị hệ thống.

## 5. Các yếu tố quyết định mức độ tác động

### 5.1. Loại dữ liệu và mức nhạy cảm

Thông tin công khai đã được phép phân phối có đặc tính khác hồ sơ định danh, dữ liệu về sức khỏe hoặc bí mật thương mại. Tuy nhiên, **không phân loại chỉ dựa vào tên cột**. Tên người trong một danh sách tham dự sự kiện công khai có thể khác cùng tên gắn với ghi chú cá nhân, lịch sử hoạt động hoặc địa chỉ riêng.

### 5.2. Khả năng nhận diện và liên kết

Các trường được bút danh hóa hoặc băm vẫn có thể liên kết với cá nhân khi có bảng ánh xạ, dữ liệu phụ trợ hoặc phương pháp suy đoán thích hợp. Một báo cáo tổng hợp theo nhóm quá nhỏ đôi khi cũng làm lộ thông tin về từng người. Đánh giá mức tác động phải xét **khả năng nhận diện lại trong bối cảnh tiếp cận dữ liệu**.

### 5.3. Quy mô và độ tập trung

Việc lộ một bản ghi và toàn bộ dữ liệu của nhiều năm có thể khác nhau về phạm vi ảnh hưởng. Nhưng **quy mô không phải yếu tố duy nhất**: một hồ sơ đơn lẻ chứa thông tin đặc biệt nhạy cảm hoặc một secret có quyền cao vẫn có thể có tác động lớn.

### 5.4. Độ mới, thời hạn hiệu lực và khả năng sử dụng

Dữ liệu càng mới có thể càng có ích cho một số loại lạm dụng, nhưng thông tin cũ vẫn có thể gây hại. Với secret, cần kiểm tra **còn hiệu lực hay không**; với dữ liệu vị trí hoặc thói quen, cần xét mức chi tiết và khả năng suy ra thông tin hiện tại.

### 5.5. Bối cảnh người nhận

Chia sẻ trong nhóm có chức năng hợp lệ khác việc công khai ra internet hoặc đưa sang bên thứ ba không có quyền. Đánh giá cần xác định **ranh giới tin cậy** và khả năng kiểm soát việc sao chép, tái phân phối sau khi tiết lộ.

### 5.6. Nghĩa vụ bảo mật và tác động kinh doanh

Hợp đồng, chính sách tổ chức và yêu cầu pháp luật có thể khiến sự cố tiết lộ một tập dữ liệu phát sinh nghĩa vụ cụ thể. Cần tham vấn người có thẩm quyền thay vì mặc định mọi dữ liệu cá nhân đều có cùng mức phạt hoặc cùng thủ tục ứng cứu.

## 6. Đặt mức confidentiality impact trong một thang minh họa

Tổ chức có thể dùng thang định tính để đánh giá. Bảng dưới đây là **mẫu bốn mức**, không đại diện cho một tiêu chuẩn pháp lý hoặc hệ phân loại phổ quát.

| Mức impact minh họa | Diễn giải hậu quả nếu tiết lộ | Ví dụ để thảo luận |
| --- | --- | --- |
| **Low (thấp)** | Tác động đến tính bí mật không đáng kể hoặc có phạm vi nhỏ, dễ kiểm soát, không có cơ sở rõ về thiệt hại đáng kể. | Thông tin đã được phê duyệt công bố; một bản ghi vận hành không nhạy cảm và không liên kết được theo kịch bản. |
| **Moderate (trung bình)** | Có ảnh hưởng hữu hình nhưng giới hạn; cần khắc phục và có thể làm gián đoạn một phần hoạt động hoặc lộ thông tin nội bộ. | Quy trình nội bộ thông thường bị gửi nhầm cho người ngoài; bộ tài liệu dự án chưa công bố nhưng không có bí mật tác động cao. |
| **High (cao)** | Hậu quả đáng kể tới cá nhân, khách hàng, hoạt động kinh doanh hoặc nghĩa vụ bảo mật; có khả năng phát sinh lạm dụng hoặc chi phí khắc phục lớn. | Tập dữ liệu định danh kèm liên hệ/địa chỉ ở quy mô đáng kể; điều khoản thương mại nhạy cảm bị tiết lộ. |
| **Critical (rất cao)** | Hậu quả nghiêm trọng hoặc lan rộng, khó đảo ngược; có thể mở đường truy cập tài sản đặc biệt nhạy cảm hoặc ảnh hưởng nhiều đối tượng. | Secret có đặc quyền cao còn hiệu lực hoặc tập dữ liệu cực kỳ nhạy cảm, quy mô và khả năng khai thác lớn. |

**Không gán mức chỉ từ ví dụ.** Một “email” trong trường hợp riêng và một bảng có email kết hợp lịch sử mua/địa chỉ có thể khác nhau. Tổ chức cần định nghĩa **ngưỡng, người duyệt và ví dụ chuẩn** phù hợp với phạm vi hoạt động của mình.

### Cách chấm nhất quán

1. Ghi kịch bản tiết lộ cụ thể, đối tượng bị ảnh hưởng và giả định.
2. Đánh giá từng nhóm hậu quả với lý do và chứng cứ.
3. Xác định mức tác động tổng hợp theo phương pháp tổ chức (ví dụ lấy mức hậu quả nghiêm trọng nhất có cơ sở, thay vì trung bình hóa tùy ý).
4. Lưu lý do quyết định, độ tin cậy và những thông tin còn thiếu.
5. Nhờ owner và các chuyên gia liên quan rà soát với tài sản có tác động cao.
6. Xem lại khi phạm vi, mục đích, dữ liệu ghép, người nhận hoặc secret thay đổi.

Khi thang phân loại dữ liệu dùng các tên như Public/Internal/Confidential/Restricted, không nên **đồng nhất tự động** các tên đó với Low/Moderate/High/Critical. Impact là **một đầu vào**; quy tắc ánh xạ impact sang nhãn phải được xây và phê duyệt riêng.

## 7. Confidentiality impact dẫn đến phân loại và control ra sao?

~~~mermaid
flowchart TD
    A["Kiểm kê tài sản và luồng dữ liệu"] --> B["Mô tả kịch bản tiết lộ"]
    B --> C["Đánh giá tác động tới cá nhân, tổ chức, đối tác"]
    C --> D["Xác định impact và lý do"]
    D --> E["Áp chính sách để đề xuất nhãn phân loại"]
    E --> F["Xác định mục đích, trường, bản ghi và bên nhận"]
    F --> G["Chọn kiểm soát theo rủi ro tại từng điểm xử lý"]
    G --> H["Kiểm tra quyền, payload, log, bản sao, retention"]
    H --> I{"Dữ liệu hoặc ngữ cảnh đổi?"}
    I -- "Có" --> B
    I -- "Không" --> J["Rà soát và quản lý bằng chứng"]
    J --> I
~~~

Đánh giá impact **không phải mục tiêu cuối**. Nó giúp trả lời dữ liệu có cần phạm vi bảo vệ chặt hơn không, sau đó owner cùng đội bảo mật/kỹ thuật chuyển kết quả thành yêu cầu thực thi.

| Yếu tố gây tác động | Control có thể cân nhắc | Cách giảm phạm vi mất tính bí mật |
| --- | --- | --- |
| Dữ liệu có thể nhận diện cá nhân. | Giới hạn trường/bản ghi; phân quyền theo nhiệm vụ; masking khi hiển thị. | Ít người đọc và ít dữ liệu được trả hơn. |
| Khối lượng dữ liệu tập trung lớn. | Phân đoạn quyền, giới hạn export, giảm bản sao hoặc tổng hợp sớm. | Một lỗi ít có cơ hội làm lộ cả tập dữ liệu. |
| Liên kết nhiều nguồn làm tăng nhạy cảm. | Xem lại phân loại đầu ra, giới hạn phép join và quyền vào bảng ánh xạ. | Giảm khả năng tái nhận diện hoặc suy luận. |
| Dữ liệu đi qua đối tác. | Hợp đồng dữ liệu tối thiểu, xác thực đúng bên nhận, kiểm soát mục đích và chia sẻ tiếp. | Hạn chế trường và bên có thể giữ dữ liệu. |
| Secret hoặc token còn hiệu lực. | Kho quản lý secret, quyền tối thiểu, kiểm soát truy cập, thu hồi/luân chuyển khi cần. | Giảm khả năng sử dụng secret để truy cập các tài sản khác. |
| Log, trace, backup và test có bản sao. | Lọc payload log, bảo vệ bản sao, dữ liệu test nhân tạo, retention và quản lý restore. | Giảm số điểm chứa dữ liệu có thể bị tiết lộ. |
| Dữ liệu hết mục đích nhưng còn lưu. | Lịch retention và xóa/ẩn danh phù hợp, xử lý cache/index/bản xuất. | Thu hẹp “cửa sổ thời gian” dữ liệu tồn tại và có thể bị lộ. |

**Lưu ý:** nhãn cao không tự động đòi hỏi mọi control trong bảng; cần chọn theo dữ liệu, luồng, mô hình đe dọa và nghĩa vụ. Ngược lại, nhãn thấp không cho phép bỏ phân quyền sửa hoặc cơ chế bảo vệ tính toàn vẹn và sẵn sàng.

## 8. Data minimization giúp giảm tác động như thế nào?

Mối liên hệ giữa tối thiểu hóa và confidentiality impact có hai mặt:

- **Giảm dữ liệu trước khi thu thập:** trường không thu thập không thể bị lộ từ chính hệ thống đó.
- **Giảm phạm vi ở các điểm xử lý:** API, message, báo cáo và file xuất chỉ chứa trường/bản ghi cần thiết, nên một sự cố tại điểm đó thường ảnh hưởng ít dữ liệu hơn.

Ví dụ, tác vụ phân tích tỷ lệ giao đúng hạn chỉ cần **tỉnh, thời điểm và trạng thái**. Nếu hệ thống đưa cả tên, số điện thoại và địa chỉ chi tiết sang kho phân tích, tác động khi lộ kho sẽ lớn hơn vì dữ liệu có khả năng nhận diện nhiều người. Việc lọc trường và tổng hợp sớm không thay thế mọi biện pháp bảo vệ, nhưng làm giảm phần dữ liệu nhạy cảm có thể lộ ở đích.

### Sáu giới hạn cần thiết kế

| Giới hạn | Câu hỏi | Hành động điển hình |
| --- | --- | --- |
| **Trường** | Có thật cần tên, điện thoại, địa chỉ hoặc secret? | Bỏ trường không phục vụ mục đích trước khi chuyển. |
| **Bản ghi** | Có cần toàn bộ khách hàng không? | Lọc đúng đơn, tài khoản, nhóm hoặc khoảng thời gian. |
| **Độ chi tiết** | Có thể dùng trạng thái, nhóm hoặc tổng hợp không? | Chỉ gửi số đơn theo tỉnh nếu nhu cầu là thống kê. |
| **Người nhận** | Ai thực sự cần đọc? | Chỉ cấp quyền cho dịch vụ và nhân sự có nhiệm vụ. |
| **Bản sao** | Có cần log payload, bản CSV, cache hoặc dump test? | Giới hạn và quản lý bản sao theo mục đích. |
| **Thời gian** | Dữ liệu cần tồn tại đến khi nào? | Xử lý theo retention đã phê duyệt; không giữ vô thời hạn. |

**Đừng đánh đồng masking với minimization:** việc chỉ hiển thị một phần số điện thoại giúp giảm thông tin phơi lộ trên UI nhưng database hoặc API có thể vẫn giữ toàn bộ số. Phải đánh giá từng điểm xử lý để biết dữ liệu nào thực sự tồn tại ở đó.

## 9. Tình huống hoàn chỉnh: đánh giá tác động cho hệ thống giao hàng

Một hệ thống bán hàng có các tài sản sau:

| Tài sản | Nội dung | Tình huống tiết lộ cần xét |
| --- | --- | --- |
| **A – Danh mục sản phẩm đã công bố** | Mã, tên, mô tả và giá công khai. | File được đọc bởi người ngoài. |
| **B – Hướng dẫn phối hợp nội bộ** | Quy trình xử lý đơn, không chứa secret hoặc dữ liệu riêng tư. | Tài liệu được chia sẻ nhầm cho một đối tác. |
| **C – Bảng giao nhận** | Tên, điện thoại, địa chỉ, mã đơn, lịch sử giao. | File chứa nhiều bản ghi được tải bởi tài khoản trái phép. |
| **D – Token tích hợp giao vận** | Secret của một dịch vụ để gọi API đối tác. | Token còn hiệu lực bị đưa vào log có quyền đọc quá rộng. |
| **E – Báo cáo tổng hợp** | Số đơn thành công theo tỉnh và ngày. | Dashboard bị mở công khai. |

### 9.1. Phân tích từng tài sản

**A – Danh mục công khai.** Nếu đúng là nội dung đã được phê duyệt công bố, việc người ngoài đọc không phải mất tính bí mật. Tuy nhiên quyền sửa giá hoặc mô tả vẫn phải bảo vệ vì liên quan **integrity**.

**B – Hướng dẫn nội bộ.** Có thể gây ảnh hưởng vận hành hoặc uy tín khi lộ. Mức độ phụ thuộc chi tiết thực tế: thông tin quy trình thông thường khác sơ đồ triển khai nhạy cảm. Cần kiểm tra nội dung thay vì phân loại chỉ vì tệp nằm trong thư mục nội bộ.

**C – Bảng giao nhận.** Tổ hợp định danh, liên hệ và lịch sử giao có thể gây tác động riêng tư và bị lạm dụng. Đánh giá phải xem **số bản ghi, người nhận trái phép, khả năng liên kết và nội dung lịch sử**. Nếu chỉ một đơn được xem hợp lệ bởi nhân viên giao đúng đơn thì không phải cùng một kịch bản tiết lộ.

**D – Token.** Rủi ro phụ thuộc quyền và trạng thái còn hiệu lực. Token chỉ cho phép một thao tác ít tác động khác token có quyền truy cập toàn bộ hồ sơ. Cần mô tả phạm vi quyền, khả năng thu hồi và những tài sản mà kẻ nhận token có thể tiếp cận. Nếu lộ, có thể cần thu hồi/luân chuyển và điều tra hoạt động liên quan.

**E – Báo cáo tổng hợp.** Có thể ít nhạy cảm hơn C nếu không nhận diện cá nhân. Nhưng cần đánh giá nhóm nhỏ, các chiều phân tổ và khả năng kết hợp với thông tin khác trước khi hạ nhãn hoặc chia sẻ rộng.

### 9.2. Mẫu ghi nhận impact assessment

~~~yaml
# Bản ghi minh họa để thảo luận, không phải tiêu chuẩn hoặc policy chạy tự động.
assessment_id: example-shipping-confidentiality-01
asset_id: order.shipping_contacts
owner: order_operations
scenario:
  event: unauthorized_export
  exposed_fields:
    - recipient_name
    - delivery_phone
    - delivery_address
    - order_reference
    - delivery_history
  extent: multiple_customer_records
  unauthorized_recipient: external_party
  exposure_channel: exported_csv_link
  assumptions:
    - data_is_linkable_to_individuals
    - external_party_can_copy_the_file
impacts:
  individuals: privacy_and_possible_targeted_misuse
  organization: incident_response_and_trust_impact
  partners: assess_contractual_duties_if_applicable
impact_rating:
  scale: illustrative_four_level
  value: high
  rationale: identifiable_contact_location_and_history_at_scale
classification:
  proposed_label: confidential
  policy_ref: approved_internal_classification_policy
  status: requires_owner_and_security_review
minimization_actions:
  - export_only_authorized_fields
  - scope_rows_to_approved_business_purpose
  - aggregate_before_analytics_sharing
controls_to_verify:
  - object_level_authorization
  - export_access_controls
  - no_contact_fields_in_logs
  - backup_and_test_data_protection
  - retention_of_exports
review_triggers:
  - new_recipient
  - new_data_field
  - larger_exposure_scope
  - new_joinable_data_source
~~~

**Giải thích:** mức High và nhãn Confidential ở đây chỉ là **đề xuất minh họa dựa trên giả định**. Để sử dụng thật, phải đối chiếu thang đánh giá và chính sách phân loại đã được phê duyệt. YAML là hồ sơ quyết định, không tự ngăn việc export CSV.

## 10. Đánh giá tác động phải theo toàn bộ đường đi dữ liệu

Nếu chỉ đánh giá database chính, sẽ bỏ qua các điểm làm phát sinh confidentiality impact khi bị lộ:

~~~mermaid
flowchart LR
    F["Biểu mẫu / API"] --> P["Dịch vụ đơn hàng"]
    P --> D[("Order DB")]
    D --> Q["Queue / event"]
    Q --> X["Đối tác giao vận"]
    D --> A["Kho phân tích"]
    P -. "Log/trace" .-> L[("Observability")]
    D -. "Snapshot" .-> B[("Backup")]
    D -. "Trích xuất" .-> T[("Test / staging")]
    A --> R["Báo cáo / export"]
~~~

Tại mỗi điểm hoặc đường truyền, cần hỏi:

1. Đang chứa **những trường, bản ghi và mức chi tiết** nào?
2. Có tạo **bản sao bền vững hoặc tạm thời** không?
3. Những người/hệ thống nào có thể truy cập, và theo mục đích nào?
4. Nếu điểm đó bị lộ, phạm vi tác động có lớn hơn dữ liệu nguồn đã đánh giá không?
5. Dữ liệu có được kết hợp, tổng hợp, bút danh hóa hoặc làm giàu từ nguồn khác không?
6. Có **thời hạn lưu/xóa** và quy trình xử lý khi khôi phục backup không?
7. Có **bằng chứng** về quyền, nội dung payload, log và bản sao không?

Đặc biệt, các đường qua **logging, dead-letter queue, cache, bản xuất CSV, backup và môi trường test** có thể giữ nội dung nhạy cảm ngay cả khi giao diện chính không hiển thị chúng. Data map phải phản ánh các điểm thật sự tồn tại, không khẳng định mọi thành phần đều có cùng một loại bản sao.

## 11. Dùng confidentiality impact để ưu tiên kiểm soát và ứng cứu

### 11.1. Ưu tiên trước khi có sự cố

Với tài sản có hậu quả tiết lộ lớn, cần quan tâm trước đến các điểm dễ làm lộ nhiều dữ liệu:

- API có quyền xuất hàng loạt hoặc thiếu giới hạn theo đối tượng.
- Tài khoản dịch vụ được cấp quyền rộng hơn nhu cầu.
- Kho log ghi request body, token hoặc dữ liệu định danh.
- Dữ liệu sản xuất được nhân bản nguyên dạng sang test/staging.
- Tệp export có liên kết công khai hoặc không có lịch xóa.
- Backup hoặc kho phân tích có quyền đọc rộng hơn nguồn.

Không suy rằng “impact cao” nghĩa là sự cố chắc chắn xảy ra. Ưu tiên cuối cùng cần đánh giá thêm khả năng xảy ra, hiệu quả control và rủi ro còn lại theo phương pháp tổ chức.

### 11.2. Khi phát hiện sự cố lộ lọt

Đánh giá confidentiality impact giúp **phân loại mức khẩn cấp và phạm vi điều tra**, nhưng không thay thế quy trình ứng cứu. Một trình tự tổng quát:

1. **Xác định và khoanh vùng:** tệp/tài sản nào, kênh nào, thời điểm nào và quyền nào có thể đã bị sử dụng sai?
2. **Bảo vệ chứng cứ phù hợp:** thu thập dấu vết cần thiết theo quy trình, tránh tạo thêm bản sao nhạy cảm không được bảo vệ.
3. **Đánh giá dữ liệu và phạm vi:** trường, số bản ghi, người bị ảnh hưởng, thời hạn dữ liệu và khả năng liên kết.
4. **Đánh giá người nhận/khả năng khai thác:** chỉ một tài khoản nội bộ, đối tác ngoài phạm vi hay công khai trên internet? Có secret cần thu hồi?
5. **Kiểm soát kênh gây lộ:** xử lý quyền chia sẻ, API, khóa bí mật, bản xuất hoặc cấu hình; không kết luận đã xóa được dữ liệu người khác sao chép nếu chưa có bằng chứng.
6. **Chuyển cấp và đáp ứng nghĩa vụ:** làm việc với đội ứng cứu, data owner, security, privacy/legal và các bên cần tham gia theo quy trình.
7. **Ghi nhận, cải tiến:** cập nhật data map, phân loại, control, retention, kiểm thử và bài học vận hành.

**Không tự đặt thời hạn thông báo hoặc mức phạt theo một quy định giả định.** Nghĩa vụ và thời gian xử lý phụ thuộc khu vực pháp lý, quan hệ hợp đồng, loại dữ liệu và hoàn cảnh thật; phải được người có thẩm quyền đánh giá.

## 12. Kiểm chứng biện pháp giảm phạm vi tiết lộ

| Giả định/control | Phép kiểm tra đại diện | Bằng chứng mong đợi |
| --- | --- | --- |
| Chỉ nhân viên được phân công đọc chi tiết giao nhận. | Tài khoản ngoài phạm vi gọi API lấy đơn không liên quan. | Bị từ chối; không trả dữ liệu nhạy cảm. |
| Xuất dữ liệu chỉ gồm trường được phê duyệt. | Tạo export theo một use case thử và kiểm tra schema/rows. | Không có trường thừa hoặc bản ghi ngoài phạm vi. |
| Báo cáo phân tích không đưa định danh sang kho đích. | Kiểm tra dataset đầu ra và dữ liệu trung gian bằng thông tin giả. | Không chứa tên, số điện thoại/địa chỉ không cần thiết. |
| Log không chứa secret và thông tin liên hệ. | Gửi request thử với chuỗi đánh dấu đặc trưng rồi rà log/trace. | Giá trị bị cấm không xuất hiện ngoài phạm vi được duyệt. |
| Backup và test không tạo cửa ngõ ít bảo vệ hơn. | Kiểm tra quyền, nguồn seed, lịch lưu, cấu hình restore. | Không có bản sao trái chính sách, có quy trình xử lý dữ liệu sau khôi phục. |
| Dữ liệu hết hạn được xử lý. | Kiểm tra kết quả job retention và các trường hợp lỗi. | Bản ghi/bản sao quá hạn đã xử lý hoặc có ngoại lệ hợp lệ có dấu vết. |
| Chuyển nhãn khi tăng độ nhạy cảm. | Mô phỏng bổ sung trường nhạy cảm/nguồn join. | Có trigger đánh giá lại và cập nhật quyền trước khi mở rộng chia sẻ. |

**Ghi chú:** bài kiểm tra thành công cho thấy control đang hoạt động ở điều kiện thử cụ thể; không chứng minh tác động tiềm tàng đã biến mất. Mức impact có thể giữ nguyên, trong khi khả năng xảy ra hoặc phạm vi phơi lộ trong thực tế giảm nhờ control.

## 13. Sai lầm thường gặp khi đánh giá confidentiality impact

| Sai lầm | Vì sao không đúng | Cách sửa |
| --- | --- | --- |
| Đánh giá “đã mã hóa nên tác động thấp”. | Mã hóa là control; kịch bản giải mã/truy cập trái phép vẫn có thể gây hậu quả lớn. | Đánh giá tác động khi tiết lộ rồi ghi hiệu quả mã hóa riêng. |
| Coi impact và likelihood là một. | Hiếm xảy ra không có nghĩa hậu quả nhẹ. | Chấm và ghi lý do riêng; tính risk theo phương pháp tổ chức. |
| Dựa vào tên file hoặc tên cột. | Nội dung và tổ hợp dữ liệu mới quyết định khả năng tiết lộ thông tin. | Kiểm tra schema, mẫu dữ liệu an toàn và bối cảnh. |
| Chỉ đếm số bản ghi. | Một token hoặc hồ sơ cực nhạy cảm vẫn có thể gây tác động cao. | Cân nhắc độ nhạy cảm, quyền của secret và hậu quả tới cá nhân. |
| Mặc định dữ liệu băm đã ẩn danh. | Có thể bị dò, liên kết hoặc tái nhận diện. | Đánh giá khả năng liên kết trong bối cảnh nhận dữ liệu. |
| Chấm mọi tổn thất trong CIA là confidentiality. | Sửa sai và gián đoạn cần đánh giá riêng, dù có thể bắt đầu từ lộ secret. | Phân biệt thuộc tính và giải thích chuỗi hậu quả. |
| Nhãn phân loại chính là thang impact. | Chính sách nhãn có thể xét thêm nghĩa vụ, loại dữ liệu và các yếu tố khác. | Định nghĩa quy tắc ánh xạ rõ, có owner và phê duyệt. |
| Không tính log, test, backup và bản xuất. | Một bản sao ít bảo vệ có thể lộ dữ liệu như nguồn. | Theo data map để tìm tất cả điểm xử lý và nơi lưu. |
| Đánh giá một lần và không cập nhật. | Thêm trường, join, đối tác hoặc công khai có thể thay đổi tác động. | Gắn trigger rà soát vào thay đổi sản phẩm/schema/luồng. |
| Gán hậu quả pháp lý cụ thể khi chưa xác minh. | Yêu cầu khác nhau theo bối cảnh và có thể thay đổi. | Ghi nghĩa vụ cần thẩm định, chuyển bộ phận chuyên trách. |

## 14. Bài tập: đánh giá tác động cho dữ liệu đặt lịch hẹn

**Bối cảnh.** Một ứng dụng đặt lịch hẹn lưu các trường:

- Mã lịch hẹn, ngày giờ, cơ sở/phòng cung cấp dịch vụ.
- Tên, email, số điện thoại người đặt.
- Ghi chú tự do do người dùng nhập.
- Trạng thái, lịch sử thay đổi, thông tin nhắc lịch.

Hệ thống gửi nhắc qua đối tác, xuất báo cáo số lịch hẹn theo ngày, ghi log lỗi và sao lưu định kỳ. Một kỹ sư đề xuất dùng bản sao dữ liệu thật để kiểm thử và tạo liên kết tạm để nhân viên tải toàn bộ dữ liệu phục vụ debug.

**Yêu cầu thực hành:**

1. Xây **ba kịch bản tiết lộ** khác nhau: (a) một lịch hẹn bị xem sai quyền; (b) cả file export bị công khai; (c) log lỗi chứa ghi chú tự do và liên hệ.
2. Với mỗi kịch bản, xác định tài sản, trường, quy mô, người nhận trái phép, khả năng liên kết và hậu quả có cơ sở.
3. Chấm impact bằng thang Low/Moderate/High/Critical **minh họa**, ghi rõ giả định và các yếu tố còn thiếu; không suy chỉ từ số bản ghi.
4. Đề xuất nhãn phân loại theo **chính sách giả định có ghi rõ**, rồi chỉ ra vì sao nhãn và impact không hoàn toàn đồng nhất.
5. Thiết kế control ở API, export, log, đối tác nhắc lịch, test, backup và retention để giảm phạm vi dữ liệu có thể bị lộ.
6. Nêu ít nhất bốn phép kiểm tra và tiêu chí đánh giá lại nếu ghi chú bắt đầu chứa loại thông tin đặc biệt nhạy cảm.

### Gợi ý giải

Một file export chứa tên, liên hệ, lịch hẹn và ghi chú tự do của nhiều người thường có phạm vi ảnh hưởng rộng hơn một yêu cầu API được giới hạn một bản ghi. Nhưng nội dung ghi chú có thể làm tăng độ nhạy cảm **ngay cả với một bản ghi**. Nếu lịch hẹn liên quan hoạt động có tính riêng tư cao, việc suy ra thông tin từ tên cơ sở, thời điểm và người đặt cũng cần được xem xét.

Đối với luồng nhắc lịch, chỉ gửi thông tin cần thiết để gửi thông báo tới bên được duyệt; không mặc định chuyển ghi chú tự do hoặc toàn bộ lịch sử. Với báo cáo số lượt theo ngày, có thể tổng hợp trước khi chuyển và xem xét nhóm quá nhỏ. Log chỉ giữ metadata chẩn đoán cần thiết; test ưu tiên dữ liệu nhân tạo hoặc được khử định danh và đánh giá phù hợp. Export phải giới hạn người, phạm vi trường/bản ghi và lịch xử lý; backup cần có quyền và chu kỳ giữ riêng.

Kiểm tra khả thi: dùng tài khoản không có quyền truy vấn lịch hẹn; thử export bằng vai trò thường; đưa chuỗi đánh dấu vào ghi chú giả và tìm trong log/trace; kiểm tra payload gửi đối tác; kiểm tra nguồn seed test và dữ liệu sau khôi phục backup.

**Câu hỏi tự kiểm tra:** nếu một bảng chỉ chứa năm trường nhưng một trong số đó đủ để nhận diện và gây ảnh hưởng lớn cho một người khi bị lộ, vì sao “chỉ có năm trường” không thể là lý do chấm impact thấp?

## 15. Checklist đánh giá confidentiality impact

Trước khi phê duyệt phân loại hoặc cho phép luồng dữ liệu mới, hãy tự trả lời:

1. **Kịch bản lộ lọt đã rõ chưa?** Có biết tài sản, trường, đối tượng nhận, kênh và phạm vi?
2. **Ai có thể bị ảnh hưởng?** Có xem hậu quả tới cá nhân, tổ chức, đối tác và hệ thống phụ thuộc?
3. **Có khả năng liên kết hoặc tái nhận diện không?** Dữ liệu dẫn xuất/nhóm nhỏ có cần đánh giá riêng?
4. **Impact được chấm độc lập với likelihood chưa?** Có ghi giả định, lý do và độ tin cậy?
5. **Đã áp đúng chính sách phân loại chưa?** Có người chịu trách nhiệm phê duyệt và cơ chế chuyển mức?
6. **Có thể giảm dữ liệu trước không?** Có trường, bản ghi, độ chi tiết, bên nhận hoặc bản sao không cần thiết?
7. **Control có đi theo data map không?** Đã kiểm tra API, queue, đối tác, log, export, backup và test?
8. **Retention và xóa có cơ sở rõ chưa?** Có lịch duyệt, cách xử lý bản sao và ngoại lệ?
9. **Có bằng chứng hiệu lực không?** Đã thử quyền sai, payload dư, log chứa thông tin cấm và dữ liệu sau restore?
10. **Khi thay ngữ cảnh, ai rà soát lại?** Có trigger cho thêm trường, tăng quy mô, đối tác/nguồn join mới hoặc secret đổi quyền?

**Confidentiality impact là đánh giá hậu quả khi thông tin đến tay bên không được phép, không phải một nhãn bảo mật hay phép đo xác suất.** Khi đánh giá dựa trên kịch bản rõ ràng, tổ chức có thể chọn mức phân loại có căn cứ, giảm dữ liệu thừa, giới hạn người nhận, bảo vệ mọi điểm xử lý và ghi bằng chứng cho các quyết định. Điều đó giúp biến chính sách phân loại và tối thiểu hóa thành biện pháp thực tế nhằm giảm phạm vi và hậu quả có thể phát sinh khi tính bí mật bị xâm phạm.
