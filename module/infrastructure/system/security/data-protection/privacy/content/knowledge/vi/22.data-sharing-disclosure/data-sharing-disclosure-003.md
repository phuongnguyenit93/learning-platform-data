# Data disclosure khác data access

**Chương:** Chia sẻ và tiết lộ dữ liệu  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích và giảm thu thập đến thông báo minh bạch, quyền của chủ thể, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

Một quản trị viên doanh nghiệp của LearnHub có tài khoản được gán quyền xem tiến độ các khóa do công ty phân công. Trong một bản phát hành, endpoint báo cáo vô tình trả thêm lịch sử khóa người học **tự mua**, ghi chú yêu cầu hỗ trợ và điểm dự đoán “nguy cơ bỏ học”. Nhật ký chưa ghi nhận ai đã bấm “Tải xuống”, nhưng những trường này đã được trả về trong response cho trình duyệt của quản trị viên. Đây là **data access**, **data disclosure**, hay cả hai?

Một kỹ sư khác cần đọc log an toàn để xử lý sự cố đăng nhập. Họ được cấp quyền tạm và chỉ đọc các mã lỗi trong phạm vi ticket. Có người cho rằng “cứ có ai truy cập dữ liệu là đã tiết lộ dữ liệu ra ngoài”. Kết luận đó cũng không chính xác.

**Data access (truy cập dữ liệu)** và **data disclosure (tiết lộ/cung cấp dữ liệu cho bên nhận)** liên quan chặt chẽ, có thể xảy ra đồng thời, nhưng là **hai góc nhìn khác nhau về một luồng xử lý**:

- **Access** hỏi: **chủ thể nào có thể hoặc đã đọc, lấy, sửa, sử dụng dữ liệu nào, qua quyền/kênh nào, trong bối cảnh nào?**
- **Disclosure** hỏi: **dữ liệu nào đã được bộc lộ, truyền, công bố hoặc làm sẵn có cho bên nhận nào, vì mục đích gì, và với phạm vi/điều kiện nào?**

Một lần truy cập nội bộ có kiểm soát **không tự đồng nghĩa tiết lộ cho bên thứ ba**. Ngược lại, khi server trả dữ liệu dư cho một bên nhận, **việc cung cấp/tiết lộ có thể đã xảy ra dù không có hành động tải file riêng biệt**. Ranh giới cụ thể của các thuật ngữ, thế nào là “bên nhận” và trường hợp nào có nghĩa vụ pháp lý phụ thuộc **luật áp dụng và vai trò thực tế của các bên**.

> **Lưu ý pháp lý:** Trong nhiều chế độ bảo vệ dữ liệu, *truy cập*, *tiết lộ bằng truyền dữ liệu* hoặc *làm sẵn có dữ liệu* đều có thể là những hình thức **xử lý dữ liệu cá nhân**, nhưng các định nghĩa và hệ quả cụ thể không hoàn toàn giống nhau. “Disclosure” không mặc nhiên đồng nghĩa *vi phạm*, *data breach*, *bán dữ liệu*, *chuyển dữ liệu xuyên biên giới* hay *đòi hỏi đồng ý trong mọi trường hợp*. Tài liệu này là khung học tập và thực hành quản trị, không thay tư vấn pháp lý hoặc xác định tư cách controller/processor theo luật liên quan.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa và phân biệt **quyền truy cập**, **sự kiện truy cập**, **tiết lộ**, **chia sẻ**, **truyền**, **công bố công khai**, **bên nhận** và **vi phạm dữ liệu**.
2. Phân tích trường hợp **chỉ có access**, **access kèm disclosure**, **disclosure xảy ra khi chưa thấy log đọc**, và **truy cập/tiết lộ không được phép**.
3. Biết vì sao **RBAC/least privilege/need-to-know** là cần nhưng **không đủ** để kiểm soát bên nhận, mục đích, payload và vòng đời bản sao.
4. Thiết lập quy tắc cho luồng **nội bộ, B2B/B2C, API, SDK, analytics, nhà cung cấp, tệp export, email, AI và dữ liệu suy luận**.
5. Phân biệt **quyền được truy cập dữ liệu của chủ thể dữ liệu** với quyền truy cập kỹ thuật của nhân viên.
6. Lập **data flow/recipient map, purpose–data–recipient matrix, kiểm soát trước disclosure, audit và hồ sơ quyết định**.
7. Nhận diện **privacy harm** của tiết lộ sai bối cảnh, ngay cả khi không có tấn công hoặc rò rỉ hệ thống.
8. Kiểm thử được giao diện, API, dữ liệu downstream và bản sao; biết khi nào cần chuyển cấp đánh giá **Privacy/Legal, Security, PIA/DPIA hoặc incident response**.

## 2. Data access: ba nghĩa cần tách ra

Trong vận hành, “access” có thể được dùng cho ba điều không giống nhau:

| Cách dùng | Ý nghĩa | Ví dụ | Bằng chứng cần tìm |
|---|---|---|---|
| **Access entitlement / capability** | Một chủ thể **có quyền hoặc khả năng** truy cập. | Role Support có permission đọc trạng thái khóa. | Policy RBAC/ABAC, grant, hiệu lực, phạm vi. |
| **Access attempt** | Một yêu cầu **được gửi tới** hệ thống để truy cập. | Agent gọi API hồ sơ ngoài ticket. | Request log, decision allow/deny, correlation. |
| **Actual access / retrieval** | Dữ liệu **được truy xuất, trả về hoặc sử dụng**. | Endpoint trả trạng thái ghi danh cho nhân viên hỗ trợ. | Response, access event, query, resource/field scope. |

Không thể kết luận “đã đọc hết dữ liệu” chỉ từ việc **có quyền SELECT**. Ngược lại, chỉ dựa vào log click UI không thể chứng minh dữ liệu chưa từng đi vào **response, cache, batch job hay export**.

### Access không chỉ là xem bằng mắt

Access có thể gồm truy vấn API, đọc database, lấy bản sao từ cache, xử lý tự động bởi dịch vụ, đọc qua SDK, mở file hoặc truy xuất dữ liệu để tính toán. Người nhận không nhất thiết phải thấy bảng hiển thị: **máy cũng có thể truy cập và xử lý dữ liệu cá nhân**.

### Quyền truy cập luôn phải có phạm vi

Một quyền `learner.read` không tự giải quyết **bản ghi nào, trường nào, tenant nào, mục đích nào, thời điểm nào và ai được tiếp tục nhận kết quả**. Các điều kiện này cần được kiểm chứng khi hệ thống thực hiện quyền.

## 3. Data disclosure: “làm dữ liệu sẵn có cho ai?” là câu hỏi trọng tâm

Trong bài, **disclosure** được dùng theo nghĩa thực hành: **một hoạt động làm thông tin được truyền, bộc lộ, công bố hoặc sẵn có cho một bên nhận hoặc nhóm người nhận xác định**, bao gồm hoạt động chủ động và một số trường hợp ngoài ý muốn. Phân định pháp lý chính xác phải theo luật áp dụng.

Các hình thức thường gặp:

- **Truyền có cấu trúc:** API gửi hồ sơ tới dịch vụ/đối tác, B2B report, webhook.
- **Cung cấp qua giao diện:** dashboard trả thông tin cho người được cấp quyền.
- **Xuất bản sao:** CSV, PDF, báo cáo email, file được tải hoặc đẩy vào kho của bên khác.
- **Công khai:** hồ sơ/cột dữ liệu bị đưa lên trang, bucket hoặc đường dẫn công khai.
- **Tiết lộ trong lời nói hoặc văn bản:** Support gửi screenshot hoặc chuyển tiếp ticket có nội dung riêng tư.
- **Làm sẵn có dữ liệu:** cấp quyền chia sẻ rộng cho thư mục chứa dữ liệu; cần đánh giá liệu dữ liệu đã được tiết lộ trong khung pháp luật/thực tế cụ thể hay mới tạo nguy cơ truy cập.
- **Tiết lộ ngoài dự kiến:** API trả trường dư, giao nhầm recipient, báo cáo chéo tenant hoặc log bị gửi tới bên không có quyền.

**Không cần một sự kiện “download” mới có disclosure**. Nếu response đã chứa các trường không phù hợp và được gửi cho trình duyệt của một bên nhận, luồng cung cấp dữ liệu đã xảy ra. Tuy nhiên, **khả năng truy cập chưa được dùng** và **việc bên nhận đã thực sự xem/thu thập** là hai sự kiện khác nhau; trong đánh giá cần tránh suy diễn thiếu bằng chứng.

## 4. So sánh trực diện: access và disclosure

| Chiều so sánh | Data access | Data disclosure |
|---|---|---|
| **Câu hỏi cốt lõi** | Ai hoặc dịch vụ nào có thể/đã truy cập dữ liệu? | Dữ liệu được cung cấp/làm sẵn có cho bên nhận nào? |
| **Trọng tâm** | Quyền và hành vi truy cập tài nguyên. | Ranh giới người nhận, nội dung được tiết lộ và mục đích cung cấp. |
| **Sự kiện thường thấy** | SQL query, GET API, đọc file, mở ticket. | API response cho client, gửi email, xuất CSV, cấp link chia sẻ, webhook vendor. |
| **Không nhất thiết có** | Không nhất thiết có bên nhận **mới hoặc bên ngoài**. | Không nhất thiết có thao tác tải xuống hay click đọc riêng biệt. |
| **Kiểm soát nổi bật** | Authentication, authorization, scope, JIT, least privilege. | Purpose/recipient review, field minimization, contract, channel, transfer, retention. |
| **Bằng chứng điển hình** | Access grants, decision logs, resource IDs, thời hạn role. | Data flow, recipient list, payload, delivery logs, share permissions, export inventory. |
| **Rủi ro đặc trưng** | Đọc sai người, quyền thừa, lạm dụng quyền nội bộ. | Chia sẻ sai đối tượng, tiết lộ ngoài mục đích, bản sao mất kiểm soát. |
| **Quan hệ với pháp luật** | Có thể là hoạt động xử lý cần điều kiện phù hợp. | Có thể là hoạt động xử lý với nghĩa vụ riêng về người nhận, thông báo, hợp đồng hoặc chuyển dữ liệu. |

**Điểm quan trọng:** access và disclosure là **hai lăng kính bổ sung**, không phải hai tập hoàn toàn tách rời. Một nhân viên đọc dữ liệu người học qua API có thể đồng thời là một hoạt động làm dữ liệu sẵn có cho người nhận trong phạm vi nội bộ theo cách hiểu pháp lý nhất định. Để phân tích thực tế, nên mô tả **ai biết được thông tin gì, thông qua luồng nào, trước và sau đó ai kiểm soát** thay vì tranh luận chỉ bằng một nhãn.

## 5. Ma trận bốn tình huống để tránh nhầm lẫn

| Tình huống | Access | Disclosure | Phân tích |
|---|---|---|---|
| Kỹ sư được gán role đọc log nhưng chưa thực hiện truy vấn. | **Có entitlement**, chưa xác nhận actual access. | Chưa đủ bằng chứng có luồng cung cấp dữ liệu cụ thể. | Kiểm tra quyền có cần thiết và nguy cơ khả dụng. |
| Support mở đúng ticket và nhận trạng thái khóa tối thiểu. | **Actual access có kiểm soát**. | Dữ liệu được cung cấp trong luồng hỗ trợ nội bộ; cách phân loại disclosure phụ thuộc bối cảnh/luật. | Kiểm soát nhiệm vụ, purpose, field và người nhận. |
| API B2B trả điểm AI ngoài phạm vi cho client. | Có **retrieval/delivery**, dù UI ẩn điểm. | **Đã đưa thông tin vào response tới bên nhận**, có nguy cơ disclosure ngoài phạm vi. | Kiểm tra raw payload, client/cache và hậu quả. |
| Dữ liệu cá nhân được đưa lên trang công khai nhưng chưa biết ai truy cập. | Chưa chứng minh lượt đọc cụ thể. | Dữ liệu **được làm sẵn có cho công chúng**; cần đánh giá sự kiện/luật. | Không dùng “không thấy download” để kết luận vô hại. |
| Dữ liệu đã xử lý thành kết quả tổng hợp phù hợp và chia sẻ trong giới hạn đã xác minh. | Hệ thống có truy cập nguồn để tổng hợp. | Có chia sẻ **kết quả**; tính chất dữ liệu và nghĩa vụ tùy khả năng nhận diện/bối cảnh. | Kiểm tra nhóm nhỏ, bộ lọc và tái nhận diện. |
| Người học tự xem hồ sơ của chính mình. | Có actual access theo quyền. | Hệ thống cung cấp dữ liệu cho chính người học; không thể mặc định là “tiết lộ trái phép”. | Kiểm soát xác minh danh tính và không trả dữ liệu người khác. |

**Không dùng bảng như một định nghĩa pháp lý bất biến.** Nó giúp phân tích **sự kiện truy cập, dữ liệu được cung cấp và bên nhận**, từ đó tham vấn đúng quy định áp dụng.

## 6. Disclosure không đồng nghĩa data breach

**Data disclosure** có thể là một hoạt động hợp lệ trong dịch vụ, ví dụ gửi thông báo tới chính người dùng, cung cấp thông tin cho đơn vị xử lý theo chỉ dẫn phù hợp, hoặc báo cáo đào tạo theo phạm vi đã xác định.

**Personal data breach** trong các khung pháp luật thường gắn với **sự cố an toàn** dẫn đến những hậu quả như tiết lộ/truy cập trái phép, mất mát, thay đổi hoặc hủy dữ liệu; cách định nghĩa và nghĩa vụ báo cáo thay đổi theo luật.

| Trường hợp | Có thể là disclosure? | Có nhất thiết là breach? |
|---|---|---|
| Hệ thống gửi email nhắc học tối thiểu cho đúng người và theo điều kiện hợp lệ. | Có hoạt động cung cấp nội dung. | **Không**, nếu đúng phạm vi và bảo vệ cần thiết. |
| Báo cáo doanh nghiệp chứa khóa B2C tự mua ngoài phạm vi. | Có khả năng disclosure không phù hợp. | Cần **đánh giá sự kiện và định nghĩa pháp lý**; không tự kết luận/loại trừ. |
| Tài khoản bị chiếm quyền đọc hồ sơ. | Có thể là truy cập hoặc tiết lộ trái phép. | Có thể kích hoạt quy trình incident/breach, cần xem bằng chứng. |
| Nhân viên có quyền hợp lệ dùng hồ sơ cho mục đích HR chưa được đánh giá. | Có thể có sử dụng/tiết lộ sai mục đích. | Không phải mọi sai mục đích đều là **security breach** theo cùng định nghĩa; vẫn có thể là vi phạm quyền riêng tư. |
| API đặt dữ liệu ở public URL không bảo vệ. | Có thể làm dữ liệu sẵn có ngoài ý muốn. | Cần xử lý như sự kiện rủi ro; đánh giá khả năng truy cập, dữ liệu, tác hại và luật. |

**Không chờ xác định xong thuật ngữ breach mới ngăn lộ dữ liệu đang xảy ra.** Phối hợp Security/Privacy để hạn chế luồng, bảo toàn bằng chứng cần thiết và đánh giá nghĩa vụ phản hồi theo pháp luật/quy trình.

## 7. Disclosure không đồng nghĩa bán dữ liệu, consent hoặc chuyển xuyên biên giới

Ba sự nhầm lẫn phổ biến:

1. **“Disclosure = bán dữ liệu”: sai.** Tiết lộ có thể xảy ra khi gửi API cho nhà cung cấp, chia sẻ nội bộ, trao trả cho chủ thể hoặc báo cáo cho đối tác, dù không có giao dịch bán.
2. **“Mọi disclosure đều cần consent”: không có quy tắc toàn cầu như vậy.** Căn cứ/điều kiện xử lý phù hợp phải được đánh giá theo hoạt động, luật và quan hệ thực tế; đồng ý hợp lệ chỉ là một cơ chế trong những bối cảnh nhất định.
3. **“Disclosure = chuyển dữ liệu ra nước ngoài”: sai.** Tiết lộ có thể diễn ra trong cùng hệ thống hoặc cùng quốc gia; chuyển dữ liệu xuyên biên giới có điều kiện riêng khi phát sinh.

Một hoạt động có thể **đồng thời** là disclosure, chia sẻ với bên nhận và chuyển dữ liệu xuyên biên giới; cũng có thể chỉ là cung cấp dữ liệu cho người học mà không có bên xử lý nước ngoài. Hãy đánh giá **dòng chảy thực tế**, không gắn sẵn kết luận từ tên thuật ngữ.

## 8. Ai là bên nhận? Phân biệt người dùng, nhân viên và tổ chức

Để xác định disclosure, cần biết **ai được làm cho biết/sẵn có dữ liệu** và người đó có vai trò gì trong hoạt động.

| Bên nhận có thể có | Ví dụ | Điều cần đánh giá |
|---|---|---|
| **Chính chủ thể dữ liệu** | Học viên tải thông tin tài khoản của mình. | Xác minh, phạm vi quyền, tránh dữ liệu người khác. |
| **Nhân viên/bộ phận nội bộ** | Support đọc ticket, Finance đọc giao dịch. | Need-to-know, mục đích, role, nhiệm vụ và giới hạn trường. |
| **Khách hàng B2B** | Admin doanh nghiệp xem tiến độ đào tạo. | Chỉ chương trình được phép, người nhận và dữ liệu liên quan. |
| **Nhà cung cấp dịch vụ** | Email vendor gửi lời nhắc, cloud hosting lưu dữ liệu. | Vai trò, hợp đồng, chỉ dẫn, biện pháp, subprocessor, retention. |
| **Đối tác kinh doanh độc lập** | Đơn vị được cung cấp một tập dữ liệu theo mục đích riêng. | Căn cứ và điều kiện chia sẻ, tư cách mỗi bên, người nhận, thông báo. |
| **Cơ quan có thẩm quyền** | Yêu cầu cung cấp thông tin theo quy trình pháp luật. | Thẩm quyền, căn cứ, phạm vi, bảo vệ và bằng chứng. |
| **Công chúng/người dùng Internet** | Trang/bucket/API công khai dữ liệu. | Cơ sở công bố, rủi ro tái sử dụng và sai mục đích. |
| **Hệ thống tự động/AI tool** | Prompt hoặc webhook gửi dữ liệu tới một dịch vụ ngoài. | Nhà cung cấp, đầu vào/đầu ra, lưu để training, bên nhận phụ. |

**Nhân viên cùng công ty** không vì thế có quyền biết tất cả. **Một dịch vụ trong cùng hệ thống** cũng không tự được dùng dữ liệu cho mục đích mới. Ranh giới tổ chức, hạ tầng và pháp lý phải được mô tả riêng để tránh ngộ nhận.

## 9. Controller, processor, recipient và “third party”

Trong các khung pháp lý có các thuật ngữ này, chúng phục vụ **những chức năng khác nhau**:

- **Controller:** chủ thể/tổ chức quyết định mục đích và phương tiện xử lý theo định nghĩa pháp luật liên quan.
- **Processor:** xử lý dữ liệu thay mặt controller theo điều kiện và chỉ dẫn phù hợp.
- **Recipient:** bên mà dữ liệu được tiết lộ/cung cấp; một số luật có quy tắc và ngoại lệ cụ thể trong định nghĩa.
- **Third party:** có thể là khái niệm pháp lý riêng, **không đồng nghĩa mọi recipient** hoặc mọi processor.

Một tổ chức có thể đóng vai trò khác nhau theo **từng hoạt động**. Bên bán nền tảng B2B có thể xử lý tiến độ theo chỉ dẫn trong một hoạt động, nhưng quyết định mục đích xử lý tài khoản riêng trong một hoạt động khác. **Tên hợp đồng hoặc nhãn “vendor” không đủ để kết luận**.

### Ví dụ so sánh

| Luồng | Câu hỏi cần hỏi | Điều không được mặc định |
|---|---|---|
| LearnHub → email vendor | Vendor có dùng dữ liệu chỉ để gửi thư hay cho mục đích riêng? | “Vendor” luôn là processor trong mọi hoạt động. |
| LearnHub → báo cáo cho doanh nghiệp A | Doanh nghiệp quyết định gì về dữ liệu, phạm vi và người học? | “Khách hàng trả tiền” nên được nhận mọi dữ liệu. |
| LearnHub → công cụ AI bên ngoài | Có lưu prompt/output, training hoặc nhà thầu phụ không? | “AI API” chỉ đọc tạm rồi tự xóa mọi thứ. |
| LearnHub → bộ phận Security nội bộ | Người nhận có nhiệm vụ và quyền gì? | Mọi chuyển giao nội bộ đều hợp lệ vì cùng tổ chức. |

**Khi chưa xác định được vai trò pháp lý, không tự phát hành luồng chia sẻ** dựa trên suy đoán. Giao Privacy/Legal các facts về **mục đích, quyết định, người nhận, nguồn, hợp đồng và data flow** để đánh giá.

## 10. Nội bộ cũng có disclosure hoặc dùng sai phạm vi

Một nguyên tắc hữu ích là: **“cùng doanh nghiệp” không bảo đảm “cùng nhiệm vụ/mục đích”**.

Ví dụ:
- Support chuyển ticket có thông tin sức khỏe cho Marketing để chọn gói quảng cáo.
- Security cung cấp log đăng nhập cho HR để xếp hạng năng suất.
- Data team xuất tập huấn luyện có dữ liệu hỗ trợ riêng tư cho nhóm ML khác.
- Product gửi screenshot có email và điểm bài thi thật vào kênh thảo luận lớn.

Các tình huống có thể làm thông tin **được biết hoặc sẵn có cho nhóm người nhận mới**, đồng thời phát sinh hoạt động dùng dữ liệu mới. Kiểm tra theo **luồng và mục đích**, không chỉ đơn vị nào sở hữu server.

### Những kiểm soát thường cần

- Phân quyền theo nhiệm vụ/ticket, role và mục đích.
- Hạn chế trường và bản ghi trước khi chia sẻ.
- Chọn kênh cộng tác có phân quyền phù hợp.
- Ngăn sao chép production vào môi trường thử nghiệm không kiểm soát.
- Rà soát quyền khi nhân viên chuyển bộ phận.
- Có data use agreement/nội quy và đào tạo phù hợp.
- Audit ở mức đủ để xác định actor, action, recipient, không lưu raw payload không cần.

**Audit sau khi chia sẻ không thể thay việc giới hạn trước khi dữ liệu được tiếp nhận.**

## 11. B2B/B2C: cùng email, khác quyền và người nhận

Một người học có thể vừa tự mua khóa B2C vừa tham gia khóa do doanh nghiệp A phân công. Doanh nghiệp có thể cần báo cáo tình trạng chương trình đào tạo, nhưng không tự được nhận **mọi hoạt động học cá nhân**.

### Bảng phân định

| Dữ liệu | Nhu cầu cung cấp có thể có | Điều không tự suy ra |
|---|---|---|
| Trạng thái hoàn thành khóa được A phân công. | Báo cáo cho admin có quyền theo chương trình A khi điều kiện xử lý phù hợp. | Mọi admin cùng email domain có quyền. |
| Lịch sử khóa B2C tự mua. | Phục vụ chính học viên trong quan hệ dịch vụ cá nhân. | Admin A được xem vì người học là nhân viên. |
| Ticket hỗ trợ riêng tư. | Giải quyết yêu cầu được giao. | Gửi nguyên văn cho quản lý đào tạo. |
| Log an toàn của tài khoản. | Bảo vệ truy cập và điều tra theo mục đích. | Dùng để chấm năng suất. |
| Điểm AI dự đoán bỏ khóa. | Hỗ trợ học viên nếu hoạt động được đánh giá. | Đưa vào báo cáo HR như sự thật về năng lực. |
| Dữ liệu thanh toán cá nhân. | Hóa đơn/hoàn tiền hoặc quyền của người học. | Chuyển cho doanh nghiệp dù giao dịch không liên quan. |

### Access khác disclosure ở đâu?

- **Access control:** kiểm tra role `B2B_PROGRAM_ADMIN`, tenant A, chương trình P1 và các bản ghi thực sự thuộc P1.
- **Disclosure control:** xác định **cột được cung cấp** cho admin A, **mục đích báo cáo**, hành vi API/CSV, giới hạn người nhận và bản sao/retention.
- **Legal/privacy review:** xác định quan hệ và các điều kiện xử lý theo luật; cả hai loại kiểm soát kỹ thuật không thay thế review này.

**Giao diện không hiển thị một trường không có nghĩa trường chưa được disclosed.** Phải kiểm tra **API response và bản xuất**.

## 12. Hành trình dữ liệu: vị trí access và disclosure trong một flow

~~~mermaid
flowchart LR
    U["Người học B2C/B2B"] --> APP["Web/App"]
    APP --> AUTH["Identity + authorization"]
    APP --> LS["Learning Service"]
    LS --> DB["Progress DB"]
    LS --> EVENT["Approved event schema"]
    EVENT --> BI["Analytics / warehouse"]
    LS --> NOTI["Notification service"]
    NOTI --> VEN["Delivery vendor"]
    BI --> REP["B2B reporting API"]
    REP --> ADM["Authorized enterprise admin"]
    DB --> RIGHTS["Rights / retention workflow"]
    BI --> RIGHTS
    VEN --> RIGHTS
    REP --> RIGHTS
~~~

**Các điểm access** có thể là app đọc tiến độ, Data job đọc event, Support tra cứu DB, admin gọi API. **Các điểm disclosure** cần xem riêng khi dữ liệu **đi tới recipient mới hoặc được làm sẵn có**: notification vendor, báo cáo admin, export CSV, công cụ phân tích và dịch vụ tích hợp.

### Câu hỏi cho mỗi mũi tên

1. **Loại dữ liệu** nào di chuyển? Trường, bản ghi, định danh và suy luận?
2. **Mục đích** của luồng và điều kiện pháp luật liên quan là gì?
3. **Actor và recipient** là ai? Có quan hệ controller/processor hoặc bên nhận độc lập không?
4. **Access scope** nào giới hạn đúng người/tenant/program?
5. **Disclosure scope** nào giới hạn payload, bên nhận và khả năng chuyển tiếp?
6. **Thông báo/lựa chọn** có phù hợp, được triển khai đúng lúc khi cần?
7. **Dữ liệu nằm ở đâu sau đó**, ai giữ, giữ bao lâu và xử lý quyền thế nào?
8. Có **bản sao/cache/log/AI output** mới cần đánh giá không?
9. Chuyện gì xảy ra nếu **bị gửi sai** và ai có trách nhiệm phản ứng?

**Vẽ đường dữ liệu mà không ghi recipient/purpose vẫn chưa đủ cho một disclosure review**. Ngược lại, một policy chia sẻ bằng văn bản không chứng minh payload thực tế.

## 13. API response có thể là disclosure ngay cả khi UI “không hiện”

Một lỗi thường gặp trong ứng dụng là backend trả về **full entity**, frontend chỉ chọn vài trường để hiển thị.

~~~json
{
  "program_learner_ref": "L-102",
  "assigned_course_ref": "SEC-PRIV-01",
  "completion_state": "IN_PROGRESS",
  "private_b2c_purchases": ["PERSONAL-COURSE-A"],
  "support_note": "Sample sensitive free-text",
  "dropout_risk_score": 0.81
}
~~~

Trong dashboard báo cáo doanh nghiệp, **ba trường đầu** có thể phục vụ mục đích được đánh giá; ba trường sau **không tự phù hợp**. Nếu JSON trên được truyền tới client của admin doanh nghiệp, dữ liệu đã **được cung cấp qua response**. Không thể lấy việc UI chỉ render `completion_state` làm bằng chứng rằng không có disclosure của các trường khác.

### Hướng khắc phục

- Áp **response allowlist** ở server theo use case và recipient.
- Kiểm tra row/tenant/program scope trước khi truy vấn/trả kết quả.
- Tách các DTO/endpoint theo mục đích; tránh trả full profile cho mọi vai trò.
- Thử bằng **network inspector, integration tests và contract tests**, không chỉ ảnh chụp giao diện.
- Xem cache, GraphQL query, batch API và CSV export có lặp lại dữ liệu dư không.
- Khi phát hiện tiết lộ ngoài phạm vi đã xảy ra, phối hợp đầu mối sự cố/privacy để **đánh giá và hạn chế tác động**, không chỉ sửa UI.

## 14. Access grant chưa dùng và URL chia sẻ chưa được nhấp

Cần phân biệt hai tầng chứng cứ:

- **Capability/exposure:** có quyền hoặc một URL/file đã được làm sẵn có cho nhóm người có khả năng truy cập.
- **Confirmed retrieval:** có bằng chứng request, response, download hoặc cách nhận nội dung cụ thể.

### Ba trường hợp

1. Quyền vào thư mục hồ sơ được cấp nhầm cho nhóm lớn; log không cho thấy ai mở. Tổ chức **phải đánh giá nguy cơ sẵn có và mức phơi bày**, không tự tuyên bố “chưa có disclosure” chỉ vì không có log đọc.
2. Một signed URL chứa dữ liệu cá nhân được gửi tới sai email, người nhận chưa nhấp. **Liên kết và quyền có thể đã được tiết lộ**, tác hại phụ thuộc khả năng dùng, nội dung và bằng chứng; nên thu hồi link và chuyển đánh giá.
3. API đã trả body có dữ liệu dư cho client. Ngay cả khi client không render, có **bằng chứng delivery** ở mức response, nên không thể xem chỉ là “quyền lý thuyết”.

**Tránh cả hai kết luận cực đoan:** “không có click nghĩa là không hề có rủi ro” và “bất cứ ai có quyền đều chắc chắn đã đọc mọi hồ sơ”. Thu thập chứng cứ tương xứng và phân loại rủi ro trung thực.

## 15. Export và download tạo thêm một vòng đời dữ liệu

Access tới dashboard thường nằm trong hệ thống có session, authorization và audit. **Export** đưa dữ liệu vào file có thể tiếp tục tồn tại trên thiết bị, email, ổ dùng chung hoặc nhà cung cấp khác, kể cả sau khi role bị thu hồi.

| Bước | Access control cần xem | Disclosure control cần xem |
|---|---|---|
| Người dùng mở dashboard. | Role, tenant, record, field. | Dữ liệu nào được cung cấp trên màn hình/response? |
| Nhấn Export CSV. | Có **permission export** riêng không? | Có giảm cột/dòng, đúng recipient và mục đích không? |
| Tạo file nền. | Job/service account được truy xuất gì? | Có thêm trường từ join khác không, có ghi file ở bucket rộng không? |
| Cấp URL tải. | URL có scope, TTL, xác thực phù hợp không? | Có làm file sẵn có cho bên khác không? |
| File được chuyển tiếp. | App role có thể không còn kiểm soát file. | Người nhận mới, hợp đồng, điều kiện và tác hại? |
| Hết mục đích. | Thu hồi quyền link/file khi khả thi. | Retention, xóa bản sao, xử lý yêu cầu quyền và bằng chứng. |

**Role `report.read` không nên tự đồng nghĩa `report.export` hoặc `report.share_external`.** Export phải có policy theo **action, người nhận và dữ liệu được tiết lộ**.

## 16. Nhà cung cấp dịch vụ: access kỹ thuật và disclosure cần quản trị cùng nhau

Khi LearnHub tích hợp dịch vụ gửi email, hosting, phân tích hoặc hỗ trợ, nhà cung cấp có thể được **truy cập** dữ liệu qua API/hệ thống hoặc **nhận** dữ liệu đã chuyển tới họ. Quyền kỹ thuật chỉ là một phần của câu chuyện; cần xem mục đích, vai trò pháp lý và toàn vòng đời.

### Những câu hỏi trước khi mở luồng

| Nhóm câu hỏi | Ví dụ cần trả lời | Bằng chứng có thể cần |
|---|---|---|
| **Mục đích** | Vendor giúp gửi email nhắc hạn khóa hay tự phân tích khách hàng? | Tài liệu chức năng, data flow, phạm vi dịch vụ. |
| **Loại dữ liệu** | Có cần email đích, template, khóa; có cần điểm/ghi chú không? | Field allowlist, schema request/response. |
| **Vai trò các bên** | Vendor xử lý theo chỉ dẫn hay có mục đích riêng? | Đánh giá Privacy/Legal và điều khoản phù hợp. |
| **Quyền kỹ thuật** | API key/service account có thể đọc/ghi gì? | Scope/permissions và test. |
| **Disclosure** | Những trường nào thực tế được gửi/làm sẵn có? | Payload trace đã giảm dữ liệu, integration test. |
| **Bên phụ** | Có subprocessor hoặc dịch vụ khác nhận dữ liệu không? | Danh sách nguồn nhận và cơ chế thông báo/thay đổi. |
| **Địa điểm** | Xử lý/lưu ở đâu và có chuyển dữ liệu cần điều kiện riêng không? | Data location/transfer review theo luật. |
| **Lưu giữ/quyền** | Vendor giữ dữ liệu bao lâu, xử lý xóa/sửa hoặc kết thúc hợp đồng thế nào? | Retention, DPA/hợp đồng, workflow và xác nhận phù hợp. |
| **Sự cố** | Ai thông báo, cô lập và cung cấp bằng chứng khi có gửi sai? | Incident/escalation contact và điều kiện hợp đồng. |

### Data minimization cho dịch vụ thông báo

Một payload giả định:

~~~json
{
  "delivery_template": "ASSIGNED_COURSE_REMINDER",
  "destination_ref": "VERIFIED_DESTINATION_REFERENCE",
  "course_display_label": "Bao ve du lieu",
  "due_date": "2026-12-15"
}
~~~

Không tự gửi `full_learner_profile`, `support_ticket_content`, `risk_score` hoặc toàn bộ câu trả lời bài thi cho vendor gửi thư. **Mỗi field được cung cấp tạo thêm phạm vi disclosure cần có lý do**.

### Đừng dừng ở contract

Hợp đồng phù hợp **không tự bảo đảm SDK hoặc API đang tuân thủ**. Có thể đã ký thỏa thuận cho mục đích gửi email, nhưng thư viện lại gửi IP, device ID và event ngoài schema. Cần **kiểm tra network, quyền SDK, event và retention thực tế**, đặc biệt sau phiên bản nâng cấp.

## 17. API keys, SDK và truy cập tự động có thể làm lộ dữ liệu

**Máy truy cập dữ liệu cũng là access.** Một SDK hoặc service account có thể âm thầm nhận và gửi thông tin cá nhân mà người dùng không nhìn thấy.

### Ba kịch bản

1. **Phân tích sản phẩm:** SDK thu thời điểm mở bài, ID thiết bị và sự kiện click rồi gửi tới nền tảng bên ngoài. Có access tại client, truyền qua mạng và disclosure tới recipient được cấu hình.
2. **AI API:** một nhân viên dán ticket chứa thông tin sức khỏe vào prompt của công cụ bên ngoài. Có hoạt động cung cấp dữ liệu cho một bên nhận mới, bất kể bên đó gọi là “assistant”.
3. **Báo cáo nội bộ:** warehouse service token được cấp quyền đọc nhiều bảng, nhưng job định kỳ chỉ tính tổng hợp và gửi kết quả cho dashboard. Cần đánh giá **access nguồn**, đồng thời xem **nội dung được cung cấp** trong dashboard có khả năng tái nhận diện hay không.

### Yêu cầu kiểm soát

- **Service principal riêng** theo môi trường/chức năng, quyền tối thiểu.
- **Allowlist event và dữ liệu**, phân tách các mục đích đáng tách.
- Review **thời điểm SDK khởi chạy** và điều kiện xử lý hoạt động tùy chọn khi cần.
- Không nhận nguồn claim về tenant/role từ client mà không xác minh.
- Hạn chế dữ liệu trong log, retry queue, dead-letter queue và công cụ quan sát.
- Test **payload trước/sau bản cập nhật SDK**; có trigger review vendor.
- Xem điều khoản dùng lại dữ liệu, training/retention và quyền của chủ thể khi có AI.
- Nếu không đủ điều kiện xử lý, **không bật luồng** chỉ vì hệ thống có thể kết nối.

## 18. Mục đích và căn cứ: “được đọc” không đồng nghĩa “được tiết lộ”

Một tổ chức có thể có dữ liệu cá nhân **hợp lệ cho mục đích A** nhưng việc cung cấp cho bên nhận để phục vụ **mục đích B** vẫn cần đánh giá riêng.

| Dữ liệu | Mục đích ban đầu | Đề xuất mới | Câu hỏi cần xác minh |
|---|---|---|---|
| Email | Đăng nhập/khôi phục tài khoản. | Chuyển cho đối tác quảng cáo. | Mục đích, căn cứ, người nhận, minh bạch, lựa chọn và luật áp dụng? |
| Tiến độ B2B | Thực hiện chương trình đào tạo. | Cung cấp cho quản lý nhân sự để chấm kỷ luật. | Tác động, quan hệ lao động, tính tương xứng, điều kiện mới? |
| Log an toàn | Phát hiện sự cố. | Báo cáo giờ làm việc. | Có mục đích mới và nghĩa vụ bảo vệ nhân viên không? |
| Ticket Support | Giải quyết yêu cầu. | Huấn luyện mô hình AI bên thứ ba. | Dữ liệu bất ngờ/nhạy cảm, vai trò bên nhận, căn cứ, giảm dữ liệu? |
| Điểm AI | Đề xuất hỗ trợ học. | Xuất cho doanh nghiệp như đánh giá năng lực. | Độ tin cậy, quyền, hệ quả và quyết định tự động khi liên quan? |
| Dữ liệu giao dịch | Thanh toán/chứng từ. | Chia sẻ cho nhà cung cấp gửi thư marketing. | Có thực sự cần cùng dữ liệu, căn cứ và phạm vi không? |

### Hai lỗi suy luận phổ biến

**Lỗi 1:** “Kỹ sư có quyền SELECT nên được gửi dữ liệu cho đối tác.” — Quyền kỹ thuật **không tạo mục đích hoặc căn cứ xử lý mới**.

**Lỗi 2:** “Khách hàng đồng ý với điều khoản dịch vụ nên mọi disclosure đều hợp lệ.” — Cần xem **đối tượng, thông tin, tính chất đồng ý khi sử dụng, mục đích cụ thể, quyền và luật áp dụng**; không coi một checkbox là giấy phép vô hạn.

## 19. Minh bạch: người dùng cần biết điều gì về disclosure?

Một thiết kế minh bạch phải giúp cá nhân **hiểu dữ liệu nào được xử lý, mục đích, loại bên nhận và quyền liên quan** theo phạm vi luật yêu cầu và thực tế hoạt động.

### Nội dung cần được kiểm tra

1. **Dữ liệu:** trường, nhóm dữ liệu hoặc thông tin suy luận có liên quan.
2. **Mục đích:** vì sao việc cung cấp cho bên nhận cần thiết, có nhiều mục đích đáng tách không.
3. **Người nhận:** loại tổ chức/bộ phận/đối tác và chi tiết phù hợp yêu cầu pháp luật.
4. **Căn cứ/điều kiện xử lý:** phù hợp với hoạt động và luật áp dụng, không tự chế.
5. **Thời điểm:** thông tin xuất hiện trước hoặc đúng ngữ cảnh khi có yêu cầu.
6. **Lựa chọn:** có cơ chế đồng ý/từ chối/rút hoặc kiểm soát khác khi phù hợp.
7. **Lưu giữ và quyền:** dữ liệu có thể tồn tại ở đâu, giữ theo tiêu chí nào, cách yêu cầu quyền.
8. **Thay đổi:** nếu thêm bên nhận hoặc mục đích đáng kể, khi nào cần cập nhật thông báo/review.

### Layered notice

Có thể dùng bản ngắn gần điểm thu hoặc điểm chia sẻ, dẫn tới thông tin chi tiết. Ví dụ cạnh chức năng báo cáo cho doanh nghiệp:

> “Trạng thái hoàn thành những khóa do doanh nghiệp phân công có thể được hiển thị cho quản trị viên chương trình được ủy quyền. Khóa bạn tự mua không nằm trong báo cáo này.”

Đây là **một câu UX minh họa**; tổ chức cần kiểm tra câu chữ khớp **luật áp dụng, hợp đồng, đối tượng thực và payload thật**. Nếu API vẫn gửi lịch sử khóa cá nhân, thông báo này **sai sự thật**, dù viết rõ ràng.

## 20. Consent và disclosure: không dùng một trạng thái cho mọi thứ

Khi một hoạt động **thực sự dựa trên đồng ý** theo luật áp dụng, hệ thống cần quản lý sự đồng ý theo phạm vi cụ thể, thay đổi/rút lại và đồng bộ với nơi xử lý. Nhưng **không phải mọi disclosure đều dựa trên consent**, và không được ép dùng consent nếu không phù hợp.

| Tình huống | Điều cần xác định | Lỗi cần tránh |
|---|---|---|
| Nhận bản tin tùy chọn từ bên thứ ba. | Mục đích, bên nhận, điều kiện đồng ý khi áp dụng. | Gộp với tạo tài khoản và bật sẵn mọi lựa chọn. |
| Gửi email dịch vụ thiết yếu. | Căn cứ/điều kiện xử lý phù hợp cho mục đích dịch vụ. | Mặc định gọi mọi thông báo là marketing hoặc mọi hoạt động cần consent. |
| Rút đồng ý cho analytics tùy chọn. | Hoạt động nào phụ thuộc trạng thái đó, cách dừng theo luật. | Chỉ tắt UI nhưng SDK/queue tiếp tục gửi. |
| Báo cáo chương trình B2B. | Quan hệ tổ chức, căn cứ, phạm vi bên nhận và minh bạch. | Cho rằng doanh nghiệp trả tiền hoặc một checkbox của nhân viên cho quyền xem mọi lịch sử. |
| Yêu cầu cung cấp theo pháp luật. | Thẩm quyền, mục đích, phạm vi và quy định liên quan. | Tự đòi consent cho mọi yêu cầu hoặc cung cấp vô điều kiện. |

**Trạng thái `CONSENT_GRANTED` không thay thế authorization**. Nó không cho bất kỳ nhân viên hay vendor đọc dữ liệu ngoài phạm vi. Ngược lại, quyền `report.export` không thay sự đồng ý khi một hoạt động thực sự có điều kiện đồng ý.

## 21. Quyền truy cập của chủ thể dữ liệu khác “data access” kỹ thuật

Cụm “data access” còn xuất hiện trong **quyền của chủ thể dữ liệu được truy cập dữ liệu cá nhân của mình** (*right of access*, trong các chế độ luật có quy định). Đây là **quyền pháp lý của cá nhân**, không phải permission `SELECT` trong IAM.

| Ngữ cảnh | “Access” nghĩa gì? | Kiểm soát/đầu ra |
|---|---|---|
| **Role của nhân viên** | Nhân viên/dịch vụ được phép đọc hay thao tác tài nguyên nào. | RBAC/ABAC/ReBAC, session, ticket, field filtering. |
| **Admin doanh nghiệp** | Actor B2B được xem thông tin trong scope hợp lệ. | Tenant/program/recipient-purpose controls. |
| **Người học dùng sản phẩm** | Truy cập tài khoản và tiến độ của mình. | Xác thực, record ownership, API response an toàn. |
| **Yêu cầu quyền của chủ thể** | Cá nhân yêu cầu thông tin/bản sao liên quan theo luật. | Intake, xác minh, tìm dữ liệu, ngoại lệ, phản hồi và bảo vệ người thứ ba. |

### Một yêu cầu quyền có thể tạo disclosure hợp lệ

Khi LearnHub cung cấp bản sao dữ liệu cho chính người học theo yêu cầu được xác minh, đây là **hoạt động cung cấp dữ liệu**; khác hoàn toàn với việc Support đọc hồ sơ để xử lý ticket. Cần bảo vệ **đúng người nhận**, tránh kẻ mạo danh hoặc người khác xem được tài liệu khi link tải không an toàn.

**Không từ chối một yêu cầu quyền hợp lệ chỉ vì dữ liệu nội bộ mang nhãn RESTRICTED.** Cần áp dụng điều kiện/exceptions đúng luật và một kênh cung cấp an toàn.

## 22. Khi xử lý yêu cầu xóa/sửa, người nhận downstream vẫn quan trọng

Nếu dữ liệu đã được cung cấp cho các hệ thống hoặc bên nhận khác, việc sửa/xóa tại nguồn **không tự sửa tất cả bản sao**.

### Ví dụ

Một học viên phát hiện tiến độ khóa sai, yêu cầu chỉnh. LearnHub cập nhật Learning DB nhưng bản báo cáo B2B đã xuất hôm trước và một bảng BI còn chứa trạng thái cũ. Người học vẫn có thể chịu tác động từ **disclosure cũ hoặc dữ liệu dẫn xuất lỗi thời**.

### Quy trình cần đánh giá

1. Xác minh yêu cầu và phạm vi quyền tương xứng.
2. Xác định **dữ liệu gốc**, nguyên nhân sai và bản ghi cần sửa.
3. Xác định các **bên nhận và bản sao** có liên quan; không chỉ người đã đọc trên UI.
4. Đánh giá nghĩa vụ thông báo/cập nhật downstream theo luật, quan hệ và khả năng thực tế.
5. Thực hiện sửa/xóa/hạn chế theo phạm vi được phê duyệt; đối soát kết quả.
6. Với export đã phát hành, xác định **cách xử lý/báo bên nhận** phù hợp quy trình.
7. Phản hồi chính xác trạng thái hoàn tất, một phần hoặc ngoại lệ có căn cứ.
8. Lưu bằng chứng tối thiểu, không tạo thêm bản sao dữ liệu riêng tư không cần thiết.

**Không hứa “đã xóa khắp nơi” khi mới xóa database chính**. Đồng thời không tự xóa tất cả chứng từ hoặc chứng cứ có nghĩa vụ giữ hợp lệ; từng loại dữ liệu cần đánh giá riêng.

## 23. Disclosure và retention: nơi nhận mới tạo vòng đời mới

Chia sẻ dữ liệu có thể tạo thêm **lịch lưu giữ, bản sao, log, cache và nghĩa vụ phối hợp**.

| Nơi dữ liệu đến | Rủi ro vòng đời | Cần có |
|---|---|---|
| Browser/client của bên nhận. | Cache, extension, download, screenshot. | Giảm payload, chỉ render/return đúng dữ liệu, cache policy. |
| File CSV tải xuống. | Lưu ổ cứng, chia sẻ email, mất kiểm soát quyền. | Giới hạn trường/dòng, thời hạn và hướng dẫn xử lý bản sao. |
| Kho BI. | Nhiều analyst, join định danh, retention khác nguồn. | Dataset access, purpose, TTL/tiêu chí và lineage. |
| Vendor gửi email. | Hệ thống log queue, lịch gửi, nhà thầu phụ. | Hợp đồng, minimization, retention, quyền và incident process. |
| SDK analytics. | Thu thêm identifiers/event ngoài chức năng cốt lõi. | Schema/purpose gating, kiểm tra network và bản sao. |
| AI tool/model. | Prompt lưu lại, đầu ra/embedding dẫn xuất, khả năng dùng để train. | Đánh giá nhà cung cấp, mục đích, lineage, thời hạn và quyền. |
| Shared drive. | Quyền kế thừa không mong muốn, link công khai. | Role/ACL, access review, thu hồi và xóa bản sao. |
| Backup. | Khôi phục dữ liệu đã xóa hoặc thông tin bị hạn chế. | Quy tắc restore, thời hạn, quyền và trạng thái theo chính sách. |

**Chỉ số an toàn không chỉ là “đã mã hóa”**. Dữ liệu mã hóa ở vendor vẫn có thể được xử lý/dùng cho mục đích sai hoặc tồn tại quá lâu; cần quản lý cả **quyền xử lý** lẫn **quyền tiếp cận**.

## 24. Chuyển dữ liệu xuyên biên giới: câu hỏi riêng khi có disclosure

Một luồng có thể đưa dữ liệu đến bên nhận hoặc hạ tầng ở quốc gia khác, nhưng **không nên đánh đồng mọi truy cập từ xa với một kết luận pháp lý duy nhất về transfer**. Các luật có định nghĩa, cơ chế và điều kiện riêng.

### Fact sheet nên cung cấp cho Privacy/Legal

- Tổ chức/bên nhận và vai trò trong từng hoạt động.
- Nguồn, điểm đến, nơi lưu, nơi truy cập hoặc hỗ trợ từ xa.
- Dữ liệu và nhóm chủ thể, tính nhạy cảm, số lượng/tần suất.
- Mục đích, căn cứ, mối quan hệ hợp đồng và bên nhận phụ.
- Kênh truyền, biện pháp kỹ thuật/tổ chức, quyền và retention.
- Quyền của chủ thể, khả năng nhận phản hồi và xử lý sự cố.
- Các quốc gia/chế độ pháp lý liên quan và thay đổi dự kiến.

**Không tự phê duyệt chuyển dữ liệu chỉ vì đường truyền TLS**. TLS giúp bảo vệ truyền thông; không thay điều kiện pháp luật về chuyển, hợp đồng, người nhận hoặc sử dụng ngoài mục đích.

## 25. Tiết lộ cho cơ quan có thẩm quyền và bên yêu cầu theo luật

Có thể phát sinh yêu cầu cung cấp dữ liệu từ cơ quan nhà nước, tòa án hoặc các bên có thẩm quyền theo quy trình. Cần phân biệt **yêu cầu** với **điều kiện phải hoặc được cung cấp**.

### Nguyên tắc quy trình

1. Xác minh nguồn yêu cầu và **thẩm quyền** trong phạm vi luật áp dụng.
2. Chuyển tới đầu mối **Legal/Privacy/Security** có thẩm quyền xem xét.
3. Xác định **mục đích, phạm vi dữ liệu, mốc thời gian, tài khoản/người bị ảnh hưởng**.
4. Đánh giá có cần **giới hạn trường, bản ghi, thời kỳ** hoặc yêu cầu làm rõ không.
5. Dùng **kênh cung cấp phù hợp**, hạn chế người nhận và giữ bằng chứng.
6. Đánh giá nghĩa vụ thông tin cho chủ thể, điều kiện bảo mật/ngoại lệ theo luật.
7. Xem lịch giữ tài liệu yêu cầu và bản sao dữ liệu đã cung cấp.
8. Bảo toàn chứng cứ cần thiết, không tự hủy hoặc sửa dữ liệu để tránh yêu cầu hợp lệ.

**Không mặc định mọi yêu cầu có chữ “cơ quan” đều hợp lệ**; cũng không tự từ chối một yêu cầu bắt buộc chỉ vì hợp đồng nội bộ cấm disclosure. Quyết định phải do người có thẩm quyền theo quy trình thực tế.

## 26. Dữ liệu suy luận và AI: recipient cần hiểu giới hạn kết quả

AI tạo các điểm, nhãn hoặc suy luận gắn cá nhân. Dữ liệu **không do người dùng trực tiếp khai** vẫn có thể là dữ liệu cá nhân và có thể gây tác hại khi được cung cấp cho bên nhận.

### Case: `dropout_risk_score`

Ban đầu LearnHub dùng điểm suy luận để **đề xuất lời nhắc hỗ trợ người học**. Sau đó khách hàng doanh nghiệp muốn đưa điểm vào báo cáo nhân sự.

| Vấn đề | Access lens | Disclosure lens |
|---|---|---|
| Người xem | Ai có role đọc bảng model output? | HR/manager có phải bên nhận được phép cho mục đích này? |
| Dữ liệu | Model output gắn learner ID và đặc trưng đầu vào gì? | Cần cung cấp điểm cá nhân hay chỉ kết quả tổng hợp/phương án khác? |
| Mục đích | Analyst đọc để đánh giá chất lượng model? | Báo cáo HR là mục đích/bối cảnh mới với hậu quả khác? |
| Độ tin cậy | Người dùng/analyst có thấy version, confidence và hạn chế không? | Bên nhận có thể hiểu suy luận là “người này thiếu năng lực” không? |
| Quyền | Người học sửa dữ liệu gốc, hỏi/đề nghị xem xét thế nào khi áp dụng? | Điểm đã gửi tới nơi nhận sẽ được cập nhật/hạn chế thế nào nếu sai? |
| Lưu giữ | Model store giữ output bao lâu? | Warehouse/HR export giữ và dùng lại ra sao? |

**Tương quan không phải nguyên nhân.** Việc một model dự đoán nguy cơ bỏ khóa không chứng minh thái độ, năng lực hay hành vi lao động của người học. Trước khi disclosure cho bên nhận có quyền lực đối với cá nhân, cần **xem mục đích, tính cần thiết, tác hại, giới hạn sử dụng và PIA/DPIA khi có điều kiện**.

## 27. Báo cáo tổng hợp cũng cần xem khả năng suy diễn

Có lúc không cần cung cấp dữ liệu từng cá nhân; báo cáo **tổng hợp** có thể đáp ứng mục đích và giảm rủi ro. Tuy nhiên không phải mọi bảng “không chứa tên” đều thật sự ẩn danh.

### Ví dụ

Doanh nghiệp A có một nhóm học **ba người**. Dashboard cho chọn chi nhánh, phòng ban và khóa, rồi trả “2/3 người chưa hoàn thành”. Khi kết hợp với danh sách phân công đã biết, quản trị viên có thể suy ra **cá nhân còn lại**. Nếu hiển thị nhiều bộ lọc chồng lấn, rủi ro tăng.

### Quy tắc xem xét

- Mức tổng hợp có **đủ nhóm**, nhưng không chỉ dựa vào một con số ngưỡng chung cho mọi bối cảnh.
- Có thể kết hợp nhiều báo cáo để **tái nhận diện** không?
- Người nhận có **thông tin ngoài hệ thống** giúp suy ra cá nhân?
- Các bộ lọc có tạo nhóm chỉ một vài người không?
- Có thể giảm số chiều, làm mờ độ chính xác hoặc gộp kỳ dữ liệu mà vẫn đạt mục đích?
- Người nhận có quyền tái sử dụng/tạo phân tích mới không?
- Khi dữ liệu thay đổi, dashboard có thể “difference attack” qua so sánh hai lần không?

**Không tự tuyên bố dữ liệu đã ẩn danh** chỉ vì xóa cột email. Cần đánh giá khả năng nhận diện trong bối cảnh bên nhận, kỹ thuật và mục đích.

## 28. Ma trận quyết định disclosure trước khi triển khai

Một **disclosure review** nên tập trung vào câu hỏi khác với một **access request** thông thường.

| Trường | Cần ghi | Câu hỏi quyết định |
|---|---|---|
| `processing_activity` | Hoạt động và mục đích cụ thể. | Disclosure phục vụ mục đích nào; có mục đích mới không? |
| `data_subjects` | Ai bị ảnh hưởng? | B2C, B2B, nhân viên, trẻ em hoặc người thứ ba? |
| `data_categories` | Trường, suy luận, mức nhận diện. | Có thể giảm dữ liệu và độ chi tiết không? |
| `source_and_lineage` | Dữ liệu từ đâu và đã biến đổi gì? | Dữ liệu có được dùng tiếp theo điều kiện phù hợp không? |
| `recipient` | Ai hoặc loại bên nhận. | Vai trò các bên, quyền truy cập và mục đích riêng? |
| `legal_review` | Căn cứ/điều kiện pháp luật và hợp đồng. | Cần thông báo, đồng ý, thỏa thuận hoặc cơ chế khác? |
| `access_scope` | Actor, role, tenant, bản ghi, field/action. | Có cần JIT, SoD, export permission riêng không? |
| `disclosure_method` | API, report, file, email, SDK, link. | Có rủi ro chuyển tiếp hoặc chia sẻ rộng không? |
| `location_and_transfer` | Điểm xử lý/lưu trữ liên quan. | Có điều kiện chuyển dữ liệu nào cần đánh giá? |
| `retention` | Thời hạn/tiêu chí, bản sao, deletion workflow. | Sau disclosure dữ liệu tồn tại ở đâu? |
| `rights_and_correction` | Truy cập/sửa/xóa/rút lựa chọn khi liên quan. | Có thể phối hợp downstream không? |
| `risk_and_mitigation` | Đường dẫn tác hại và biện pháp. | Cần PIA/DPIA hoặc review chuyên môn? |
| `verification` | Test, bằng chứng, Owner, phiên bản. | Payload và các bên nhận thực tế có khớp tài liệu? |

### Quy tắc phê duyệt

Một access grant có thể được phê duyệt cho **người làm nhiệm vụ**; disclosure tới **bên nhận hoặc mục đích mới** có thể yêu cầu **review khác**. Đừng dùng một cờ `APPROVED=true` thiếu scope cho mọi hoạt động, tenant, vendor và phiên bản.

## 29. Data contract YAML cho một luồng disclosure

Mẫu dưới minh họa cách nối **mục đích, dữ liệu, người nhận, access và vòng đời**. Đây là **DRAFT**, không phải chính sách được duyệt.

~~~yaml
flow_id: LEARNHUB_ASSIGNED_PROGRESS_TO_B2B_V1
service_name: SECURITY_DATA_PROTECTION_PRIVACY
governance_state: DRAFT_REQUIRES_REVIEW
source_service: learning_progress_service
purpose:
  id: ASSIGNED_TRAINING_REPORTING
  description: report_completion_for_authorized_enterprise_program
data_subjects:
  - learners_in_assigned_programs
data_categories:
  - program_learner_reference
  - assigned_course_reference
  - completion_state
excluded_from_this_flow:
  - personal_b2c_course_history
  - support_ticket_content
  - raw_login_events
  - payment_details
  - dropout_risk_score
access_control:
  actor_role: B2B_PROGRAM_ADMIN
  tenant_scope: server_verified_delegation
  program_scope: server_verified_program_membership
  record_check: required
  field_allowlist: required
recipient:
  category: authorized_enterprise_training_admin
  controller_processor_assessment: PENDING_CONTEXTUAL_REVIEW
  purpose_restriction: assigned_program_only
disclosure_channel:
  type: authenticated_reporting_api
  csv_export: separately_permissioned_and_reviewed
legal_privacy_review: PENDING_APPLICABLE_LAW_REVIEW
notice_review: PENDING
transfers_and_vendor_review: REVIEW_IF_APPLICABLE
retention:
  source_policy_ref: TO_BE_APPROVED
  export_policy_ref: TO_BE_APPROVED
rights_workflow_ref: PRIVACY_REQUESTS
audit:
  decision_and_scope: required
  raw_personal_payload_in_logs: prohibited_by_default
release_gate: BLOCK_UNTIL_REQUIRED_CONDITIONS_AND_TESTS_PASS
review_triggers:
  - add_data_field
  - new_recipient
  - new_purpose
  - new_ai_output
  - change_tenant_scope
  - change_export_policy
  - retention_change
~~~

### Đọc mẫu cho đúng

- **Access policy** cho phép admin có nhiệm vụ lấy đúng bản ghi và trường.
- **Disclosure policy** xác định tập dữ liệu được cung cấp cho bên nhận, **mục đích và điều kiện**.
- **Privacy/Legal review** là bước đánh giá điều kiện luật, không phải một chú thích có thể bỏ qua.
- `PENDING`/`TO_BE_APPROVED`/`BLOCK_UNTIL_REQUIRED_CONDITIONS_AND_TESTS_PASS` là trạng thái **chưa sẵn sàng phát hành**.
- Contract cần được thực thi ở API, CSV, batch, cache và các đường thực; YAML **không tự bảo vệ dữ liệu** nếu code vẫn trả full profile.

## 30. Giả mã: kiểm tra disclosure không dừng ở role

~~~text
function discloseTrainingProgress(actorContext, request):
    actor = verifyTrustedIdentity(actorContext)
    if actor is null:
        return safeDeny("AUTH_REQUIRED")

    grant = activeGrantFromAuthority(actor)
    if not grant.allows("report.read_completion"):
        return safeDeny("ACTION_NOT_ALLOWED")

    activity = approvedProcessingActivity("ASSIGNED_TRAINING_REPORTING")
    if activity is null:
        return safeReview("PROCESSING_NOT_APPROVED")

    recipient = trustedRecipientForActor(actor)
    if not activity.allowsRecipient(recipient):
        return safeDeny("RECIPIENT_NOT_ALLOWED")

    program = trustedProgramService.get(request.programRef)
    if program is null:
        return safeDeny("RESOURCE_UNAVAILABLE")

    if not authorizedForTenantAndProgram(actor, program):
        return safeDeny("RESOURCE_UNAVAILABLE")

    fields = approvedDisclosureFields(activity, recipient)
    records = queryAssignedProgramProgress(
        program=program,
        scope=actor.serverVerifiedScope,
        fields=fields
    )

    if request.action == "EXPORT":
        if not grant.allows("report.export_completion"):
            return safeDeny("EXPORT_NOT_AUTHORIZED")
        if not approvedExportChannelAndRetention(activity, recipient):
            return safeReview("EXPORT_CONDITIONS_MISSING")

    minimizedAudit(
        actorRef=actor.auditRef,
        activityRef=activity.id,
        recipientRef=recipient.id,
        resourceScope=program.ref,
        fieldSetRef=approvedFieldSetReference(fields),
        outcome="ALLOWED"
    )

    return safeResponse(records)
~~~

**Giả mã không phải production code hay cơ chế quyết định pháp lý.** Cần bổ sung xử lý lỗi, transaction, authorization theo từng record, chống BOLA/IDOR, policy caching, batch jobs, thời hạn, không lộ sự tồn tại hồ sơ ngoài quyền, chống injection, audit đúng mục đích và kiểm thử downstream. **Không tin recipient/purpose/tenant do client tự khai** khi chưa đối chiếu nguồn quyền đáng tin.

## 31. Audit access và audit disclosure: hai lăng kính bằng chứng

**Access log** giúp biết ai hoặc dịch vụ nào gọi tài nguyên, với quyết định quyền và kết quả gì. **Disclosure evidence** cần giúp xác định dữ liệu nào đã được cung cấp **cho recipient nào, qua kênh nào và theo phạm vi nào**. Hai loại bằng chứng có thể nằm cùng một hệ thống, nhưng không thể thay thế hoàn toàn cho nhau.

| Bằng chứng | Access lens | Disclosure lens | Lưu ý privacy |
|---|---|---|---|
| Actor reference. | Ai gửi request? | Actor nào đại diện cho bên nhận? | Không log thêm tên/PII nếu mã tham chiếu là đủ. |
| Permission/policy version. | Quyền nào đã cho phép hay từ chối? | Quy tắc công bố/chia sẻ nào được áp dụng? | Không ghi token/secret. |
| Resource identifier/scope. | Truy cập bản ghi, tenant, chương trình nào? | Bản ghi thuộc recipient/program nào được đưa ra? | Dùng mã tham chiếu có quyền bảo vệ. |
| Action. | Read, export, share, update? | Response, file, email, webhook hay public link? | Action name không chứng minh payload. |
| Field set/schema. | Dữ liệu nào được truy vấn? | Cột/trường nào thực sự được cung cấp? | Có thể lưu phiên bản allowlist thay vì dữ liệu thô. |
| Purpose/activity. | Nhiệm vụ nào yêu cầu truy cập? | Disclosure phục vụ mục đích đã đánh giá nào? | ID phải liên kết hồ sơ xử lý thực. |
| Recipient/endpoint. | Service hoặc actor đích? | Ai có thể nhận và chuyển tiếp? | Hạn chế lộ thông tin recipient trong log. |
| Timestamp/correlation. | Truy cập khi nào? | Gửi/nhận/cấp link khi nào? | Thời hạn và quyền xem log rõ. |
| Delivery state. | Request có được trả kết quả? | Gửi thành công, vendor ACK hay link active? | ACK không chứng minh người nhận đọc bằng mắt. |
| Export reference. | File nào được tạo, bởi ai? | Bản sao đến đâu, hết hạn thế nào? | Không đính kèm nguyên file vào audit. |

### Bằng chứng phải nói đúng mức

- **“Permission granted”** không chứng minh đã có download.
- **“HTTP 200 và body có trường X”** có thể chứng minh response mang trường X, không chứng minh người xem đã đọc bằng mắt.
- **“Email provider accepted”** không chứng minh recipient đã mở thư.
- **“Public link active”** chứng minh dữ liệu có trạng thái phơi bày/khả dụng; ai đã tải là câu hỏi khác.
- **“Xóa DB chính thành công”** không chứng minh file export hoặc vendor đã xóa.

Không ghi **nguyên payload cá nhân** chỉ để chứng minh disclosure nếu có thể dùng **schema/version, field-set reference, scope, correlation, số bản ghi và evidence hạn chế**. Ngay cả hash có thể giúp tái liên kết trong bối cảnh nào đó, nên cần kiểm soát quyền và thời hạn.

## 32. Khi nghi có disclosure sai: ứng phó có trách nhiệm

Báo cáo “admin A nhìn thấy dữ liệu khóa cá nhân B2C” không nên được đóng thành bug UI trước khi xác minh **payload và bên nhận**.

~~~mermaid
flowchart TD
    A["Phát hiện dữ liệu ngoài phạm vi"] --> B["Cô lập luồng, thu hồi quyền/link khi phù hợp"]
    B --> C["Bảo toàn log, schema và chứng cứ cần thiết"]
    C --> D["Xác định dữ liệu, chủ thể, recipient, khoảng thời gian"]
    D --> E["Tách capability, actual delivery và confirmed retrieval"]
    E --> F["Privacy/Legal/Security đánh giá nghĩa vụ và tác hại"]
    F --> G["Sửa API, role, field, recipient và downstream"]
    G --> H["Đối soát bản sao, vendor, export và yêu cầu quyền"]
    H --> I["Thông báo/phản hồi đúng thẩm quyền nếu cần"]
    I --> J["Postmortem, regression tests và kiểm tra lại"]
~~~

### Tám câu hỏi

1. **Dữ liệu gì** được cung cấp: tên, email, khóa tự mua, ticket, điểm AI, thông tin nhạy cảm?
2. **Ai nhận hoặc có khả năng nhận**: admin B2B, vendor, link công khai, người nội bộ?
3. **Có bằng chứng gì** về delivery, retrieval, download hoặc forwarding? Mức chắc chắn đến đâu?
4. **Mục đích và recipient được duyệt** khác thực tế như thế nào?
5. **Tác hại nào** có thể xảy ra đối với người học: mất quyền tự chủ, danh dự, cơ hội, an toàn?
6. **Có bản sao và downstream nào** phải cô lập, cập nhật hay xử lý?
7. **Ai có thẩm quyền** đánh giá nghĩa vụ thông báo, khiếu nại, giữ chứng cứ, phản hồi?
8. **Biện pháp nào** giải quyết nguyên nhân thay vì chỉ che trường trên giao diện?

Không tự xóa chứng cứ cần cho điều tra, cũng không sao chép dữ liệu riêng tư sang nhiều nhóm chat để “minh họa”. Dùng kênh incident phân quyền, thời hạn hợp lý và thông tin tối thiểu. **Disclosure sai không nhất thiết có nguyên nhân là hacker**; có thể do mục đích không phù hợp, role quá rộng, DTO dư trường hoặc link chia sẻ nhầm.

## 33. RACI: ai quản trị access, ai quản trị disclosure?

Ma trận sau là **ví dụ phân vai nội bộ**, không thiết lập tư cách controller/processor hoặc quyền của DPO. **R** = thực hiện, **A** = chịu trách nhiệm kết quả theo quy trình, **C** = tham vấn, **I** = nhận thông tin.

| Công việc | Product/Business | Data Owner | Privacy/Legal | Engineering/IAM | Security/Vendor Ops |
|---|---|---|---|---|---|
| Xác định mục đích của tính năng. | **A/R** | C | C | C | I |
| Chọn dữ liệu tối thiểu và recipient nghiệp vụ. | **R** | **A** theo dữ liệu | C | C | C |
| Đánh giá căn cứ, notice, quyền, transfer, hợp đồng theo luật. | C | C | **A/R** theo thẩm quyền | C | C |
| Thiết kế actor role, tenant, row/field access. | C | C | C | **A/R** | C |
| Thiết kế data contract API/export/webhook. | **A** readiness sản phẩm | C | C | **R** triển khai | C |
| Thẩm định vendor và nhà thầu phụ. | C | C | C/R pháp lý | C | **A/R** theo cơ cấu tổ chức |
| Kiểm thử access, payload, recipient và download. | **A** sản phẩm | C | C | **R** | R/C |
| Retention và quyền ở downstream. | C | **A** dữ liệu | C | **R** | R vận hành |
| Ứng phó disclosure sai hoặc incident. | C | C | C/A về nghĩa vụ khi phân công | R khắc phục | **A/R** điều phối |
| Rà soát khi thêm người nhận/mục đích/AI/SDK. | **R** khởi tạo | C | **A/R** chuyên môn | R/C | C |

Khi một hoạt động lớn có nhiều A, cần phân rã thành các quyết định con **có chủ trách nhiệm rõ**. RACI không thể dùng để chuyển toàn bộ nghĩa vụ pháp lý của tổ chức cho một nhân viên hoặc miễn điều kiện bắt buộc.

## 34. Case study: disclosure sai phạm vi trong LearnHub

### 34.1. Bối cảnh

LearnHub cung cấp khóa B2C và chương trình đào tạo B2B. Doanh nghiệp A có admin được phép xem **trạng thái hoàn thành các khóa do A phân công**. Học viên H cũng tự mua một khóa nhạy cảm về đời sống riêng và từng gửi ticket hỏi cách sửa tên. Đội Data đang thử nghiệm điểm AI dự đoán “nguy cơ bỏ khóa”.

Bản phát hành mới thay DTO gọn bằng việc serialize toàn bộ `LearnerProfile` vào response dashboard. UI chỉ hiển thị **tên khóa và trạng thái**, nhưng JSON mang thêm khóa tự mua, ghi chú ticket và điểm AI.

### 34.2. Nhìn theo access

- Admin A có role `B2B_PROGRAM_ADMIN` còn hiệu lực không? **Có**.
- Admin có quyền xem tiến độ chương trình A không? **Có**, trong phạm vi đã đánh giá.
- API đã lọc đúng tenant/program/record? **Không đầy đủ**.
- Có field allowlist ở backend? **Không**.
- Có log admin đã tải CSV? **Chưa có**; nhưng response đã được gửi.

**Kết luận:** Role hợp lệ không đủ để chứng minh access đúng bản ghi, đúng trường và đúng mục đích.

### 34.3. Nhìn theo disclosure

- **Recipient:** trình duyệt/phiên của admin doanh nghiệp A.
- **Thông tin:** tiến độ chương trình và cả khóa B2C, ticket, điểm AI.
- **Mục đích ban đầu:** báo cáo đào tạo được phân công, không mặc định bao gồm trường dư.
- **Kênh:** JSON API response, không cần click download.
- **Rủi ro tiếp diễn:** client cache, copy network body, export, forwarding, AI/BI downstream.
- **Có phải breach/vi phạm pháp lý?** Cần Privacy/Legal/Security đánh giá dữ liệu, bằng chứng, hậu quả và luật áp dụng.

### 34.4. Ma trận sửa thiết kế

| Hạng mục | Trước | Sau |
|---|---|---|
| Trạng thái hoàn thành khóa A. | Trong response. | Giữ đúng trường khi mục đích/quyền phù hợp. |
| Khóa B2C tự mua. | Bị gửi cùng profile. | Tách khỏi query/report B2B. |
| Ticket hỗ trợ. | Có trong serialized object. | Không trả trong dashboard; giới hạn role/case. |
| Điểm AI. | Trả như trường có sẵn. | Không xuất mặc định; review riêng nếu đề xuất. |
| Quyền B2B. | Role global, scope thiếu. | Tenant/program/record authorization tại backend. |
| Export CSV. | Tái dùng full object. | Permission và schema riêng; quản lý bản sao/retention. |
| Audit. | Chỉ có “opened dashboard”. | Field schema/version, recipient scope, trạng thái delivery. |
| Privacy notice. | Mô tả báo cáo theo chương trình. | Kiểm tra code thực tế khớp nội dung công bố. |

### 34.5. Hành động cần thực hiện

1. Cô lập luồng tiết lộ thừa khi cần, theo quy trình có thẩm quyền.
2. Bảo toàn chứng cứ tối thiểu: phiên bản API, response schema, actor/tenant, khoảng thời gian, file export liên quan.
3. Phân tích **actual delivery** thay vì chỉ xem role và lượt tải CSV.
4. Nhờ Privacy/Legal/Security đánh giá tác hại, luật và thông báo khi áp dụng.
5. Sửa query và DTO: chỉ đúng row theo chương trình và field allowlist.
6. Kiểm tra BI, cache, vendor, báo cáo định kỳ và bản xuất đã phát hành.
7. Regression test với học viên có B2C/B2B, ticket và AI score.
8. Thêm release gate để **trường/người nhận/mục đích mới** kích hoạt review.

### 34.6. Bài học

Một hệ thống có thể **“access allowed” theo RBAC nhưng “disclosure out of scope” theo mục đích và recipient**. Vì vậy **authorization test** và **payload/recipient review** phải đi cùng nhau. Không tìm được lượt tải xuống **không đủ** để khẳng định dữ liệu chưa được cung cấp.

## 35. Bộ kiểm thử access và disclosure

Dùng dữ liệu giả/tổng hợp khi có thể; test cần kiểm tra **body, field set, scope, người nhận và trạng thái downstream**, không chỉ ảnh UI.

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AD-01** | Chưa xác thực gọi API tiến độ. | Backend từ chối, không trả hồ sơ. |
| **AD-02** | Học viên đổi ID sang người khác. | Ngăn BOLA/IDOR bằng quyền bản ghi. |
| **AD-03** | Admin A đổi `tenant_id` thành B. | Không trả dữ liệu B. |
| **AD-04** | Người học có B2C và B2B. | Chỉ trường/chương trình có quyền trong response. |
| **AD-05** | UI ẩn ticket nhưng API trả ticket. | Contract test phát hiện và chặn. |
| **AD-06** | Role read gọi API export. | Cần action/policy export riêng. |
| **AD-07** | CSV tạo từ full database object. | Field allowlist chặn cột/dòng ngoài phạm vi. |
| **AD-08** | Signed URL báo cáo gửi nhầm. | Có đường thu hồi, đánh giá recipient và sự cố. |
| **AD-09** | Link công khai nhưng chưa có click log. | Phân biệt exposure và confirmed retrieval. |
| **AD-10** | API mang trường dư, UI không render. | Nhận diện delivery, không coi chỉ lỗi hiển thị. |
| **AD-11** | Email vendor nhận full learner profile. | Giảm payload theo mục đích; đánh giá điều kiện. |
| **AD-12** | SDK update thêm device ID. | Change review và network/schema regression. |
| **AD-13** | Analytics tùy chọn vẫn gửi sau rút đồng ý khi áp dụng. | Đồng bộ SDK/event/queue/vendor theo điều kiện. |
| **AD-14** | Marketing và thông báo dịch vụ bị gộp. | Tách purpose, căn cứ và lựa chọn liên quan. |
| **AD-15** | Data dùng ticket Support để training AI. | Đánh giá mục đích mới, dữ liệu và recipient. |
| **AD-16** | AI score mới xuất cho HR. | Chặn đến khi đánh giá điều kiện/tác hại. |
| **AD-17** | Nhóm dashboard chỉ hai người, nhiều bộ lọc. | Xem rủi ro suy diễn/tái nhận diện. |
| **AD-18** | Người học yêu cầu bản sao dữ liệu. | Xác minh, đúng scope/kênh, bảo vệ người thứ ba. |
| **AD-19** | Người học sửa tiến độ; BI/export còn cũ. | Đối soát downstream theo nghĩa vụ phù hợp. |
| **AD-20** | Xóa tại nguồn nhưng vendor chưa phản hồi. | Không báo “đã xóa mọi nơi” sai trạng thái. |
| **AD-21** | Log request chứa dữ liệu riêng tư. | Giảm log, bảo vệ quyền và retention. |
| **AD-22** | Vendor token bị thu hồi chưa có hiệu lực. | Revoke và kiểm tra đường truy cập thực. |
| **AD-23** | Thêm subprocessor/nơi lưu ở nước khác. | Review contract, recipient, transfer khi cần. |
| **AD-24** | Yêu cầu cung cấp pháp lý chưa xác thực thẩm quyền. | Không tự gửi, chuyển Legal/Privacy. |
| **AD-25** | Chỉ có permission logs, thiếu field-set evidence. | Ghi nhận bất định và cải thiện bằng chứng. |
| **AD-26** | Nhân viên gửi screenshot vào group chat rộng. | Giảm dữ liệu/kênh, xử lý sự cố chia sẻ. |
| **AD-27** | Role còn sau khi nhân viên nghỉ. | Thu hồi và xác minh token/session/downstream. |
| **AD-28** | Log an toàn được dùng chấm năng suất. | Phát hiện purpose mismatch và review. |
| **AD-29** | API thêm trường mới nhưng notice chưa cập nhật. | Review hoạt động và test data flow/UX. |
| **AD-30** | Audit chỉ ghi “HTTP 200”, không field schema. | Có chứng cứ tối thiểu xác định phạm vi cung cấp. |

**PASS** phải dựa trên hành vi thật, không chỉ checkbox “đã xem policy”. Nếu test FAIL, cần chỉ rõ **tác hại với cá nhân, nguồn, recipient và cách ngăn tái phát**.

## 36. Theo dõi hiệu lực disclosure controls

Chỉ số tốt đo **chất lượng ranh giới và bằng chứng**, không đơn thuần “ít disclosure nhất” vì cung cấp dữ liệu đúng quyền/mục đích cũng có thể cần cho dịch vụ hoặc quyền cá nhân.

| Chỉ số | Điều muốn biết | Lưu ý |
|---|---|---|
| Luồng thiếu recipient, purpose hoặc Owner. | Có điểm mù trong inventory không? | Metadata có mặt không chứng minh payload đúng. |
| Field ngoài allowlist ở API/SDK/export. | Có gửi dư dữ liệu? | Một field nhạy cảm có thể nghiêm trọng hơn nhiều lỗi nhỏ. |
| Truy cập cross-tenant/program bị chặn/phát hiện. | Có rò dữ liệu B2B/B2C không? | Không phát hiện lỗi có thể do test chưa đủ. |
| Export thiếu retention và người nhận rõ. | Bản sao có mất kiểm soát? | Không mặc định mọi export đều bất hợp pháp. |
| Vendor/SDK thay đổi không qua review. | Có recipient hoặc purpose mới? | Update ít code vẫn có thể đổi data flow. |
| Notice không khớp thực tế xử lý. | Người dùng có được thông tin đúng không? | Văn bản rõ không bù cho API sai. |
| DSAR còn chờ ở downstream. | Có tìm/sửa/xóa đúng nơi không? | Ticket đóng không chứng minh mọi bản sao đã xử lý. |
| Đánh giá rủi ro/PIA/DPIA còn hạng mục bắt buộc. | Hoạt động tác động cao có phát hành sớm? | Cần xem luật và điều kiện áp dụng. |
| Khả năng phân biệt capability/delivery/retrieval. | Có điều tra trung thực được không? | Không cần ghi raw PII để có bằng chứng. |
| Quyền export/access grant quá hạn. | Người nhận có quyền không còn cần? | IAM chỉ là một phần disclosure governance. |

## 37. Những nhầm lẫn và anti-pattern

1. **“Access và disclosure là một.”** Chúng liên quan nhưng hỏi những khía cạnh khác nhau.
2. **“Có role thì được chia sẻ.”** Role không tự cấp purpose/recipient mới.
3. **“Không click Download thì không disclosure.”** API, email, webhook hoặc link công khai có thể làm dữ liệu sẵn có.
4. **“Có quyền đọc tức chắc chắn đã đọc.”** Capability khác confirmed retrieval.
5. **“Disclosure luôn là breach.”** Có disclosure hợp lệ; nghĩa vụ tùy sự kiện/luật.
6. **“Mọi disclosure đều cần consent.”** Cần xác định cơ sở xử lý phù hợp.
7. **“Disclosure là bán dữ liệu.”** Có nhiều luồng dịch vụ/quyền khác không phải bán.
8. **“Chỉ bên ngoài công ty mới là recipient.”** Nội bộ cũng cần giới hạn người nhận/mục đích.
9. **“Processor luôn đồng nghĩa third party.”** Khái niệm pháp lý có phạm vi khác nhau.
10. **“Vendor có TLS nên gửi mọi trường được.”** Security không thay minimization.
11. **“TLS đủ cho transfer.”** Còn điều kiện luật, hợp đồng, mục đích, người nhận.
12. **“UI không hiện tức không disclosure.”** API/body/cache có thể chứa.
13. **“CSV giống dashboard.”** Export tạo bản sao và người nhận mới.
14. **“Khách hàng B2B trả tiền nên xem mọi dữ liệu.”** Cần scope chương trình.
15. **“Cùng email thì gộp B2C/B2B.”** Có thể làm sai recipient.
16. **“Log an toàn là dữ liệu kỹ thuật nên dùng cho HR.”** Mục đích khác cần đánh giá.
17. **“Ẩn email là đã ẩn danh.”** ID, nhóm nhỏ và nguồn ngoài có thể tái nhận diện.
18. **“AI score chỉ là số.”** Đầu ra gắn người có thể gây tác hại lớn.
19. **“DPA ký rồi SDK gửi gì cũng được.”** Cần test payload và subprocessor.
20. **“Xóa DB chính là xóa mọi bản sao.”** Export/BI/vendor/backup vẫn có thể tồn tại.
21. **“Access log đủ điều tra disclosure.”** Cần field, recipient và delivery evidence.
22. **“Không có log đọc nên không có rủi ro.”** Exposure phải được đánh giá riêng.
23. **“DSAR đòi cấp toàn quyền DB cho nhân viên.”** Có thể truy xuất theo case.
24. **“Privacy notice hay là đủ.”** Phải đúng với xử lý thực tế.
25. **“Bảng tổng hợp tự động an toàn.”** Nhóm nhỏ có thể suy ra cá nhân.
26. **“Chỉ đếm số record.”** Một thông tin nhạy cảm lộ sai người cũng có thể gây hại.
27. **“Hợp đồng hoàn thành disclosure review.”** Kỹ thuật và vận hành phải khớp.
28. **“Đánh giá low risk là miễn điều kiện bắt buộc.”** Không đúng.
29. **“Không khiếu nại nghĩa là không disclosure sai.”** Người dùng có thể không biết.
30. **“Không thu hồi được file thì khỏi quản lý export.”** Càng cần giảm dữ liệu trước xuất.

## 38. Bài tập có lời giải

### Bài 1 — Có quyền nhưng chưa truy vấn

**Tình huống:** kỹ sư được permission đọc kho log có IP; chưa có log truy vấn.

**Lời giải gợi ý:** Đây là **access entitlement**, chưa đủ bằng chứng actual retrieval. Xem nhu cầu, scope và thời hạn; không khẳng định người đó đã đọc hoặc tiết lộ mọi log.

### Bài 2 — UI chỉ hiện một cột

**Tình huống:** admin B2B chỉ thấy completion state nhưng JSON có email cá nhân và khóa B2C.

**Lời giải gợi ý:** Có bằng chứng dữ liệu **đã được cung cấp qua API response**. Cần field/row filtering tại server, kiểm tra ảnh hưởng và downstream; ẩn UI không đủ.

### Bài 3 — Vendor nhận quá nhiều trường

**Tình huống:** để gửi thư, vendor nhận full learner profile, ticket và điểm AI.

**Lời giải gợi ý:** Kiểm tra purpose, loại bên nhận/processor, data contract, minimization, retention và luật áp dụng. Mã hóa không biện minh cho dữ liệu dư.

### Bài 4 — Link chưa có click

**Tình huống:** báo cáo dữ liệu cá nhân nằm ở URL công khai nhiều giờ, không có download log.

**Lời giải gợi ý:** Không chứng minh ai đã đọc, nhưng có **exposure/làm sẵn có** cần xử lý và đánh giá. Thu hồi link, bảo toàn bằng chứng và xem hậu quả/nghĩa vụ.

### Bài 5 — HR muốn điểm AI

**Tình huống:** khách hàng muốn dùng `dropout_risk_score` để quyết định kỷ luật.

**Lời giải gợi ý:** Có thể là mục đích/recipient mới. Cần review tác hại, độ tin cậy, quyền người học, điều kiện pháp lý và PIA/DPIA khi phù hợp. Role admin không tự cấp phép disclosure.

### Bài 6 — Support đọc đúng ticket

**Tình huống:** agent được phân công và chỉ mở dữ liệu cần giải quyết một ticket.

**Lời giải gợi ý:** Có actual access nội bộ; không tự gọi là external breach. Xem nhiệm vụ, need-to-know, quyền và audit. Việc phân loại disclosure chính xác cần bối cảnh pháp luật.

### Bài 7 — Người học xin bản sao dữ liệu

**Tình huống:** học viên yêu cầu nhận thông tin được lưu về mình.

**Lời giải gợi ý:** Đây là **quyền truy cập của chủ thể dữ liệu** theo luật, không phải permission của nhân viên. Xác minh danh tính, phạm vi, dữ liệu người khác và kênh cung cấp.

### Bài 8 — SDK thêm device identifier

**Tình huống:** SDK cập nhật tự động gửi thêm ID thiết bị tới đối tác.

**Lời giải gợi ý:** Luồng disclosure đã đổi. Review schema/network, purpose, recipient, notice/consent khi cần, hợp đồng, thời hạn và các bản sao.

### Bài 9 — Báo cáo nhóm hai người

**Tình huống:** dashboard chỉ nói 1/2 người chưa hoàn thành, quản lý biết cả hai nhân viên.

**Lời giải gợi ý:** Có thể suy ra cá nhân; đánh giá khả năng tái nhận diện, bộ lọc, mức tổng hợp và nhu cầu xem theo người. Không mặc định phi cá nhân.

### Bài 10 — Sửa nguồn, export vẫn sai

**Tình huống:** DB đã sửa tiến độ nhưng bản export B2B chưa được đối soát.

**Lời giải gợi ý:** Xem recipient và downstream; cân nhắc nghĩa vụ cập nhật/correction, xử lý bản sao và phản hồi đúng trạng thái.

### Bài 11 — Security log chuyển HR

**Tình huống:** HR muốn dùng log đăng nhập an toàn để chấm năng suất.

**Lời giải gợi ý:** Quyền đọc log cho an toàn không tự cho phép mục đích mới. Xem điều kiện xử lý nhân viên, độ tin cậy của log và phương án ít xâm phạm.

### Bài 12 — Email tự xưng cơ quan yêu cầu cung cấp dữ liệu

**Tình huống:** bên gửi yêu cầu toàn bộ học viên nhưng không có xác minh thẩm quyền.

**Lời giải gợi ý:** Chuyển Legal/Privacy, xác minh nguồn, mục đích và phạm vi; không gửi ngay hoặc từ chối vô điều kiện. Nếu được/bắt buộc cung cấp, giới hạn dữ liệu và bảo vệ kênh.

## 39. Checklist trước khi cung cấp dữ liệu cho bên nhận

- [ ] Đã tách **access entitlement, actual access, delivery và confirmed retrieval**?
- [ ] Biết **dữ liệu nào được cung cấp, cho recipient nào, qua kênh nào và vì sao**?
- [ ] Đã xác định loại dữ liệu cá nhân, suy luận và khả năng liên kết/tái nhận diện?
- [ ] **Mục đích/căn cứ/điều kiện pháp luật** đã được đánh giá theo hoạt động?
- [ ] **Vai trò các bên, hợp đồng và recipient** rõ ràng?
- [ ] Có **purpose–data–recipient matrix** và field allowlist?
- [ ] Nguồn dữ liệu và lineage, nhất là dữ liệu AI, đã được xác định?
- [ ] Đã thử **giảm trường, dùng aggregate hoặc hạn chế độ chi tiết**?
- [ ] RBAC/ABAC/ReBAC, row/field/tenant/program được kiểm tra tại backend?
- [ ] Đã tách read, export, share và quyền cấp link?
- [ ] Có ngăn dùng dữ liệu ngoài **mục đích ban đầu** chỉ vì actor có role?
- [ ] **API, JSON, event, SDK, CSV, cache** được test payload thật?
- [ ] Dữ liệu **B2C cá nhân** không tự đi vào báo cáo doanh nghiệp?
- [ ] Ticket, log, AI score và dữ liệu nhạy cảm không tự đi tới recipient mới?
- [ ] Notice, đồng ý/lựa chọn/rút lại khi áp dụng có đúng với luồng thực?
- [ ] Vendor/subprocessor có hợp đồng, điều kiện, payload và retention đã xem?
- [ ] Luồng xử lý qua nhiều quốc gia có được đánh giá transfer theo luật liên quan?
- [ ] Yêu cầu từ cơ quan có thẩm quyền được xác minh đúng quy trình?
- [ ] Signed URL, shared folder, export có scope/kênh/TTL phù hợp?
- [ ] Có Owner và **retention** cho nguồn và bản sao/downstream?
- [ ] Có đường xử lý quyền truy cập/sửa/xóa/hạn chế ở nơi nhận?
- [ ] Đã đánh giá tác hại với cá nhân khi bên nhận **hiểu sai hoặc dùng sai** dữ liệu?
- [ ] Có xem nhu cầu PIA/DPIA khi bối cảnh và luật yêu cầu?
- [ ] Audit đủ recipient, field schema, scope, delivery state mà không giữ raw PII dư?
- [ ] Có thể phân biệt quyền được cấp, dữ liệu đã gửi và người thực sự đã đọc?
- [ ] Có incident playbook cho disclosure sai, cô lập, bằng chứng, khắc phục?
- [ ] Negative tests có sai tenant, sai người, dư field, link công khai, SDK update, export?
- [ ] RACI và release gate, Owner giải quyết blocker đã rõ?
- [ ] Thêm recipient/mục đích/model/field/địa điểm có trigger review lại?
- [ ] Không kết luận an toàn chỉ vì role hợp lệ hoặc thiếu log download?

## 40. Tóm tắt và ghi nhớ

**Data access** nhìn vào **chủ thể và khả năng/hành vi truy cập**. **Data disclosure** nhìn vào **dữ liệu được bộc lộ, cung cấp hoặc làm sẵn có cho bên nhận**, với mục đích và hậu quả của luồng ấy. Hai khái niệm **có thể chồng lấn**; đánh giá chính xác cần sự kiện cụ thể, chứng cứ và luật áp dụng, không chỉ role RBAC hoặc nút tải file.

Chuỗi câu hỏi thực hành: **Ai có quyền? → Ai thực sự truy cập? → Dữ liệu nào được trả/gửi/làm sẵn có? → Bên nhận là ai? → Mục đích và điều kiện phù hợp không? → Payload có tối thiểu không? → Bản sao đi đâu, giữ đến khi nào? → Cá nhân thực hiện quyền/sửa sai thế nào? → Bằng chứng nào xác nhận kết quả?**

**Thông điệp cuối:** Một hệ thống bảo vệ quyền riêng tư không dừng ở “người xem có role hợp lệ”. Hệ thống phải bảo đảm **đúng người được truy cập, đúng dữ liệu được tiết lộ cho đúng bên nhận, đúng mục đích, đúng phạm vi, đúng thời điểm và có bằng chứng kiểm chứng xuyên suốt vòng đời dữ liệu cá nhân**.
