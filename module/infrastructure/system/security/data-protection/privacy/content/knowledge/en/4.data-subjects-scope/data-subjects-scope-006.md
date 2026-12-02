# Bên xử lý dữ liệu (processor)

## 1. Vai trò của processor trong chương trình privacy

Trong hệ thống số, dữ liệu cá nhân thường được xử lý bởi nhiều tổ chức. Một nền tảng học tập có thể tự vận hành ứng dụng nhưng thuê nhà cung cấp lưu trữ đám mây, gửi email giao dịch, quản lý phiếu hỗ trợ, sao lưu dữ liệu hoặc phân tích hoạt động học. Tổ chức giữ vai trò **bên xử lý dữ liệu (processor)** khi xử lý dữ liệu cá nhân **thay mặt và theo chỉ dẫn của bên kiểm soát dữ liệu (controller)** trong một hoạt động cụ thể, theo cách hiểu thường gặp trong các khuôn khổ như GDPR.

Trong chương **Chủ thể và phạm vi dữ liệu** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, hiểu đúng processor giúp trả lời những câu hỏi thiết yếu của quản trị quyền riêng tư: **ai quyết định mục đích**, **ai thực hiện thao tác xử lý**, **ai tiếp nhận dữ liệu**, **ai có quyền ra chỉ dẫn**, **ai chịu trách nhiệm bảo vệ**, và **dữ liệu sẽ được trả lại hoặc xóa thế nào** khi kết thúc dịch vụ.

Bài học liên kết vai trò processor với toàn bộ vòng đời bảo vệ dữ liệu cá nhân: xác định mục đích, thu thập tối thiểu, minh bạch, **Privacy by Design**, quản lý chia sẻ, lưu giữ, xóa, thực hiện quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.

Sau bài học, người học có thể:

- Phân biệt processor với controller, joint controllers, subprocessor và bên nhận dữ liệu khác.
- Phân loại vai trò **theo từng mục đích và hoạt động xử lý**, thay vì chỉ theo tên công ty hoặc hợp đồng.
- Nhận diện các yêu cầu cốt lõi đối với thỏa thuận xử lý dữ liệu, chỉ dẫn hợp lệ và nhà xử lý phụ.
- Giải thích cơ chế phối hợp khi có yêu cầu quyền, thay đổi mục đích, sự cố, kiểm tra, lưu giữ và xóa.
- Đánh giá một chuỗi nhà cung cấp trong trường hợp nền tảng học trực tuyến.
- Áp dụng checklist để xác minh biện pháp bảo vệ thực sự vận hành.

> **Phạm vi pháp lý:** Thuật ngữ *controller* và *processor* được dùng rộng rãi, nhưng tên gọi, trách nhiệm, cơ chế hợp đồng và thủ tục khác nhau theo từng pháp luật. GDPR là một ví dụ có quy tắc rõ về hai vai trò này. Pháp luật Việt Nam cũng có các khái niệm tương ứng về chủ thể và vai trò xử lý dữ liệu cá nhân. Khi triển khai, phải xác định văn bản đang có hiệu lực, phạm vi điều chỉnh và nghĩa vụ cụ thể của từng bên; ví dụ trong bài phục vụ học tập, không phải kết luận pháp lý cho mọi tình huống.

## 2. Processor là ai và làm gì?

### 2.1. Định nghĩa chức năng

Theo cách phân biệt của **GDPR Điều 4(7)–(8)**:

- **Controller** là bên, một mình hoặc cùng bên khác, **quyết định mục đích và các phương tiện thiết yếu** của việc xử lý dữ liệu cá nhân.
- **Processor** là bên **xử lý dữ liệu cá nhân thay mặt controller**.

Controller thường quyết định *vì sao* cần xử lý, dữ liệu liên quan đến ai, phạm vi thu thập, thời gian lưu giữ và mục đích sử dụng. Processor thường thực hiện dịch vụ theo khuôn khổ chỉ dẫn: lưu trữ, truyền dữ liệu, vận hành phần mềm, xử lý yêu cầu kỹ thuật, sao lưu, phân tích theo nhiệm vụ được giao hoặc xóa khi kết thúc hợp đồng.

Processor không nhất thiết là một công ty công nghệ. Một doanh nghiệp dịch vụ nhập liệu, đơn vị vận hành tổng đài, nhà cung cấp bảng lương, cơ sở in ấn có dữ liệu định danh hoặc nhà thầu xử lý hồ sơ đều có thể là processor **đối với một hoạt động cụ thể**, nếu đáp ứng tiêu chí chức năng.

**Ví dụ:** Công ty đào tạo A quyết định thu email và tiến độ học để quản lý tài khoản người học. A thuê công ty B lưu trữ cơ sở dữ liệu và sao lưu theo hợp đồng. Nếu B chỉ vận hành hạ tầng và xử lý dữ liệu theo mục đích, phạm vi và chỉ dẫn của A, thì A thường giữ vai trò controller còn B giữ vai trò processor đối với dữ liệu học tập đó.

### 2.2. “Xử lý” rộng hơn việc đọc nội dung

Dữ liệu có thể được xử lý qua các thao tác: thu thập, ghi nhận, lưu trữ, tổ chức, truyền, truy vấn, đối chiếu, biến đổi, cung cấp, sao lưu, khôi phục, hạn chế truy cập và xóa. Một nhà cung cấp lưu trữ được mã hóa vẫn có thể tham gia xử lý dữ liệu cá nhân, ngay cả khi nhân viên của họ không nhìn thấy nội dung rõ.

Không nên kết luận “nhà cung cấp không phải processor vì họ không đọc được dữ liệu”. Cần xét **dịch vụ thực tế, vai trò đối với dữ liệu và khả năng xử lý**. Mã hóa có thể giảm rủi ro truy cập trái phép, nhưng không tự động loại trừ vai trò pháp lý.

### 2.3. Các phương tiện xử lý thiết yếu và phương tiện kỹ thuật thường ngày

Phân loại vai trò không đòi hỏi controller phải tự quyết định từng máy chủ, bản vá hay thuật toán nén. Processor có thể chọn các phương tiện **kỹ thuật, tổ chức không thiết yếu** để đáp ứng dịch vụ: cách phân vùng máy chủ, cơ chế cân bằng tải, phiên bản phần mềm, công cụ vận hành, lịch vá bảo mật trong giới hạn đã thỏa thuận.

Điểm phân biệt nằm ở câu hỏi: **bên nào quyết định mục đích và các yếu tố thiết yếu của hoạt động xử lý?**

Nếu nhà cung cấp tự quyết định dùng dữ liệu người học để quảng cáo, bán tập dữ liệu, huấn luyện mô hình cho mục đích riêng hoặc tạo hồ sơ cho khách hàng khác, thì vai trò của họ đối với hoạt động mới đó phải được **đánh giá lại**. Không thể mặc định mọi việc họ làm luôn thuộc chỉ dẫn của khách hàng.

## 3. Phân biệt các bên trong hệ sinh thái dữ liệu

| Vai trò | Câu hỏi xác định | Hoạt động minh họa | Lưu ý |
| --- | --- | --- | --- |
| **Chủ thể dữ liệu (data subject)** | Dữ liệu liên quan tới cá nhân nào? | Người học có email và tiến độ được ghi nhận | Có các quyền theo pháp luật áp dụng |
| **Controller** | Ai quyết định mục đích và phương tiện thiết yếu? | Nền tảng quyết định ghi nhận tiến độ học để người học tiếp tục bài | Phải xác định cơ sở, mục đích, tính minh bạch và trách nhiệm giải trình |
| **Processor** | Ai xử lý **thay mặt** controller theo chỉ dẫn? | Nhà cung cấp vận hành cơ sở dữ liệu học viên | Bị giới hạn bởi chỉ dẫn và nghĩa vụ áp dụng, vẫn có trách nhiệm bảo vệ riêng |
| **Subprocessor** | Processor có thuê bên khác tiếp tục xử lý thay mình? | Nhà cung cấp ứng dụng thuê dịch vụ lưu trữ phục vụ dữ liệu khách hàng | Thường cần cơ chế ủy quyền, ràng buộc nghĩa vụ và giám sát |
| **Joint controllers** | Nhiều bên **cùng xác định** mục đích/phương tiện thiết yếu? | Hai tổ chức cùng quyết định mục đích và cơ chế một chương trình học kết hợp | Phải đánh giá sự cùng quyết định; không đơn thuần vì hai bên cùng chạm dữ liệu |
| **Controller độc lập** | Bên nhận tự quyết định mục đích riêng hợp lệ? | Đối tác dùng dữ liệu cho dịch vụ riêng mà họ kiểm soát | Cần xác định cơ sở chia sẻ, trách nhiệm của từng bên và thông báo tương ứng |
| **Người được phép xử lý dưới quyền một tổ chức** | Có hành động trong phạm vi quyền của controller/processor? | Nhân viên hỗ trợ nội bộ xem phiếu theo phân quyền | Không tự động thành một pháp nhân processor độc lập |

**Không phải mọi bên nhận dữ liệu đều là processor.** Hai controller có thể chia sẻ dữ liệu cho các mục đích độc lập; một nhà cung cấp có thể thực hiện nhiều vai trò đối với những hoạt động khác nhau; một nhân viên hành động trong tổ chức không nhất thiết là processor riêng biệt.

Trong một số pháp luật còn tồn tại vai trò **bên đồng thời kiểm soát và xử lý dữ liệu**, nhưng không nên đồng nhất máy móc vai trò đó với *joint controller* của GDPR. Cần xem định nghĩa và trách nhiệm cụ thể của từng chế độ pháp lý.

## 4. Phân loại theo từng hoạt động, không theo nhãn công ty

### 4.1. Một tổ chức có thể mang nhiều vai trò

Giả sử nhà cung cấp SaaS B phục vụ nền tảng học A:

| Hoạt động của B | Ai quyết định mục đích? | Vai trò cần xem xét |
| --- | --- | --- |
| Lưu tiến độ học theo hợp đồng với A | A | B có thể là processor |
| Sao lưu dữ liệu học theo lịch trong phạm vi dịch vụ A yêu cầu | A, với lựa chọn kỹ thuật phù hợp của B | B có thể là processor |
| Quản lý nhân viên và tính lương cho chính B | B | B là controller đối với dữ liệu nhân viên của mình |
| Quản lý thông tin liên hệ khách hàng để tính phí dịch vụ của B | B, tùy mục đích và nghĩa vụ | B có thể là controller độc lập đối với dữ liệu này |
| Dùng hành vi người học của A để xây sản phẩm quảng cáo riêng | B tự xác định mục đích mới | Cần đánh giá vai trò controller của B và tính hợp pháp của hoạt động; không coi là nằm trong chỉ dẫn của A |
| Thuê C lưu trữ dữ liệu học viên của A để hoàn thành dịch vụ | A xác định mục đích chính; B thuê C để thực hiện | C có thể là subprocessor của B |

Một tuyên bố chung “B là processor” không đủ: phải ghi rõ **tập dữ liệu, mục đích và hoạt động xử lý**. Điều này tránh bỏ sót các hoạt động mà B tự quyết định mục đích.

### 4.2. Ai quyết định những gì?

Dùng bốn câu hỏi sàng lọc:

1. **Mục đích:** Ai có quyền xác định *vì sao* xử lý dữ liệu, hoặc thay đổi mục đích?
2. **Dữ liệu và chủ thể:** Ai quyết định loại dữ liệu, nhóm người bị ảnh hưởng, phạm vi và thời hạn thiết yếu?
3. **Chỉ dẫn:** Bên cung cấp dịch vụ có nghĩa vụ làm theo chỉ dẫn có thể kiểm chứng của khách hàng, hay tự quyết định cách sử dụng dữ liệu?
4. **Quyền dùng lại:** Bên cung cấp dịch vụ có thể kết hợp, bán, phân tích hoặc huấn luyện mô hình bằng dữ liệu cho mục đích riêng không?

Kết quả phải dựa trên **hoạt động thực tế** và tài liệu kỹ thuật/hợp đồng. Đặt tên “DPA”, “nhà cung cấp” hay “đối tác” không quyết định vai trò nếu quyền quyết định thực tế khác với tên gọi.

### 4.3. Hai sai lầm thường gặp

- **Cứ thuê ngoài là processor:** Đơn vị nhận dữ liệu có thể là controller độc lập nếu tự quyết định mục đích; hợp đồng dịch vụ không đủ chứng minh vai trò.
- **Cứ cung cấp công cụ là controller:** Nhà cung cấp được quyền chọn cách thực hiện kỹ thuật trong phạm vi dịch vụ vẫn có thể là processor, miễn không tự xác định mục đích và phương tiện thiết yếu của hoạt động xử lý.

## 5. Sơ đồ quan hệ controller – processor – subprocessor

~~~mermaid
flowchart TB
    DS[Người học: chủ thể dữ liệu]
    C[Nền tảng học A: controller]
    P[Nhà cung cấp SaaS B: processor]
    S1[Nhà cung cấp lưu trữ C: subprocessor]
    S2[Nhà cung cấp email D: subprocessor]
    DS -->|Cung cấp dữ liệu / thực hiện quyền| C
    C -->|Mục đích, phạm vi, chỉ dẫn và thỏa thuận| P
    P -->|Dịch vụ đã được cho phép| S1
    P -->|Dịch vụ đã được cho phép| S2
    S1 -.->|Sự cố, hỗ trợ xóa, thông tin xử lý| P
    S2 -.->|Sự cố, hỗ trợ xóa, thông tin xử lý| P
    P -.->|Báo cáo, hỗ trợ yêu cầu quyền, chứng cứ| C
~~~

Đây là **một ví dụ vai trò**, không phải cấu hình mặc định. Nếu A ký hợp đồng trực tiếp với D thay vì thuê thông qua B, D có thể là processor trực tiếp của A, không phải subprocessor của B. Nếu C hoặc D sử dụng dữ liệu để tự quyết định mục đích, phải phân loại riêng hoạt động đó.

Trong luồng chính, cá nhân thường tương tác với controller về thông báo và các quyền theo pháp luật áp dụng; processor phải hỗ trợ xử lý theo phạm vi nghĩa vụ và chỉ dẫn. Một processor cũng có thể phát sinh nghĩa vụ trực tiếp với cá nhân hoặc cơ quan có thẩm quyền trong những trường hợp pháp luật quy định.

## 6. Khi nào phải lập thỏa thuận xử lý dữ liệu?

Trong những khuôn khổ như GDPR, quan hệ controller–processor phải được điều chỉnh bằng **hợp đồng hoặc văn bản pháp lý có hiệu lực** với những nội dung cụ thể. Thỏa thuận xử lý dữ liệu thường gọi là **Data Processing Agreement (DPA)** hoặc **Data Processing Addendum**.

Một DPA có thể là một văn bản riêng hoặc một phụ lục trong hợp đồng dịch vụ. Điều quan trọng là điều khoản phải xác định rõ **hoạt động được phép** và nghĩa vụ của các bên; không đủ nếu chỉ có câu chung chung “bảo vệ thông tin khách hàng”.

### 6.1. Các nội dung cốt lõi

Theo cấu trúc thường gặp ở GDPR Điều 28(3), cần làm rõ:

| Thành phần | Câu hỏi cần trả lời | Minh họa |
| --- | --- | --- |
| Đối tượng và thời hạn | Dịch vụ xử lý dữ liệu nào, trong bao lâu? | Lưu tiến độ trong thời hạn hợp đồng và giai đoạn hoàn trả đã quy định |
| Bản chất và mục đích | Hoạt động cụ thể là gì và phục vụ việc gì? | Vận hành CSDL tài khoản theo chỉ dẫn |
| Loại dữ liệu | Trường nào được xử lý? | Mã học viên, email, trạng thái hoàn thành |
| Nhóm chủ thể | Dữ liệu liên quan đến ai? | Người học, quản trị viên được ủy quyền |
| Quyền và nghĩa vụ của controller | Ai xác định mục đích, chỉ dẫn và xử lý quyền? | A phê duyệt mục đích, thời hạn và yêu cầu xóa |
| Chỉ dẫn được ghi nhận | Bên xử lý được làm gì, kể cả chuyển dữ liệu ra nước ngoài? | Chỉ thực hiện theo chỉ dẫn hợp lệ được ghi nhận, trừ trường hợp có nghĩa vụ luật định liên quan |
| Bảo mật nhân sự | Ai được truy cập, ràng buộc bảo mật ra sao? | Chỉ nhân sự được phép và có nghĩa vụ bảo mật |
| Biện pháp an toàn | Kiểm soát kỹ thuật/tổ chức nào được yêu cầu? | Phân quyền, mã hóa, nhật ký, sao lưu, kiểm thử |
| Subprocessor | Có cần cho phép trước, thông báo thay đổi không? | Danh sách bên xử lý phụ và cơ chế phản đối khi phù hợp |
| Hỗ trợ quyền và sự cố | Ai cung cấp dữ liệu, phản hồi và bằng chứng? | B tìm dữ liệu liên quan và báo sự cố cho A |
| Đánh giá tác động | B có cung cấp thông tin để A đánh giá rủi ro không? | Cung cấp luồng, biện pháp, bên nhận và thời hạn |
| Kết thúc hợp đồng | Trả lại hoặc xóa dữ liệu; xử lý bản sao thế nào? | Export theo định dạng thỏa thuận rồi xóa theo lịch, xét nghĩa vụ lưu giữ |
| Kiểm tra, giám sát | B chứng minh tuân thủ bằng cách nào? | Báo cáo kiểm toán, hồ sơ và cơ chế thanh tra phù hợp |

Nếu dịch vụ thay đổi từ **lưu trữ** sang **phân tích hành vi hoặc tích hợp mô hình AI**, DPA và bản đồ dữ liệu có thể cần cập nhật. Hợp đồng cũ không tự động bao phủ mục đích mới.

### 6.2. Những điều khoản cần cụ thể hóa

Một mô tả “processor sẽ xử lý đúng pháp luật” khó giúp kỹ thuật triển khai. Hãy cụ thể hóa:

- **Kênh chỉ dẫn:** ticket, văn bản, giao diện quản trị, API hoặc quy trình phê duyệt; ai được quyền gửi chỉ dẫn?
- **Giới hạn sử dụng:** có bị cấm dùng dữ liệu để quảng cáo, bán lại hoặc huấn luyện mô hình riêng không?
- **Vị trí xử lý:** dịch vụ/lưu trữ ở đâu và những khu vực có thể truy cập từ xa?
- **Thời hạn phản hồi nội bộ:** bên xử lý phải chuyển thông tin sự cố, yêu cầu quyền hoặc thay đổi nhà thầu phụ trong khoảng nào để controller đáp ứng nghĩa vụ của mình?
- **Bằng chứng:** báo cáo an toàn, nhật ký, kết quả kiểm tra, xác nhận xóa và quyền kiểm tra tương ứng.

Không tự lấy một thời hạn nội bộ từ ví dụ thành thời hạn pháp luật. Thời hạn bắt buộc phụ thuộc quy định áp dụng; SLA hợp đồng cần cho phép controller đáp ứng thời hạn đó.

## 7. Chỉ dẫn của controller: nguyên tắc vận hành quan trọng nhất

### 7.1. Chỉ dẫn được ghi nhận là gì?

Một processor nên có **nguồn chỉ dẫn rõ ràng và truy vết được**: hợp đồng, tài liệu cấu hình được phê duyệt, yêu cầu dịch vụ chính thức hoặc lệnh thao tác từ người có thẩm quyền. Chỉ dẫn không phải lúc nào cũng là từng email riêng lẻ; điều quan trọng là **mục đích, phạm vi và nguồn thẩm quyền** có thể kiểm chứng.

Ví dụ chỉ dẫn:

> “Lưu mã người học, mã bài và trạng thái hoàn thành trong hệ thống phục vụ tài khoản A; không dùng dữ liệu này cho quảng cáo hoặc huấn luyện mô hình riêng; chỉ chuyển đến các subprocessor đã được phép; xử lý yêu cầu xóa theo quy trình và ngoại lệ hợp lệ.”

Một yêu cầu mơ hồ như “hãy phân tích dữ liệu khách hàng để tìm insight” cần được làm rõ: tập dữ liệu, kết quả, mục đích, người nhận, quyền sử dụng lại và thời hạn lưu.

### 7.2. Khi chỉ dẫn có dấu hiệu trái luật

Theo cơ chế GDPR Điều 28(3)(h), processor phải thông báo ngay cho controller nếu theo ý kiến của mình một chỉ dẫn vi phạm GDPR hoặc quy định bảo vệ dữ liệu liên quan của EU hoặc quốc gia thành viên. Việc xử lý phải tuân theo phạm vi luật và nghĩa vụ cụ thể; không nên mặc nhiên thực hiện một chỉ dẫn rõ ràng có dấu hiệu gây xâm hại quyền riêng tư chỉ vì khách hàng yêu cầu.

Trong quy trình nội bộ, cần có cách **nêu vấn đề, tạm dừng thao tác khi thích hợp, chuyển bộ phận pháp lý/privacy và ghi quyết định**. Không biến người vận hành thành người tự ý thay đổi mục đích dữ liệu.

### 7.3. Processor tự ý dùng dữ liệu vào mục đích riêng

Nếu processor **tự quyết định mục đích và phương tiện thiết yếu** vượt ra khỏi vai trò được giao, họ có thể bị xem là controller đối với phần xử lý đó trong phạm vi pháp luật tương ứng; dưới GDPR, Điều 28(10) đề cập hậu quả này khi processor vi phạm bằng việc tự quyết định mục đích và phương tiện.

Điều đó **không làm hoạt động mới tự động hợp pháp**. Vẫn cần đánh giá cơ sở xử lý, tính minh bạch, quyền của cá nhân và trách nhiệm phát sinh.

## 8. Subprocessor: nhà xử lý phụ và chuỗi nhà cung cấp

Subprocessor là bên do processor thuê để thực hiện một phần hoạt động xử lý dữ liệu **thay mặt controller**. Chẳng hạn, B cung cấp hệ thống quản lý người học cho A nhưng thuê C quản trị kho dữ liệu hoặc gửi email thay cho dịch vụ của B.

### 8.1. Ủy quyền trước khi thuê bên xử lý phụ

Trong GDPR Điều 28(2), processor không được thuê processor khác nếu thiếu **ủy quyền trước bằng văn bản** của controller, dưới hình thức **cụ thể** hoặc **chung**. Với ủy quyền chung, processor phải thông báo dự định bổ sung/thay thế subprocessor để controller có cơ hội phản đối.

Một danh sách subprocessor nên nêu:

| Trường | Mục đích |
| --- | --- |
| Tên pháp nhân | Xác định bên thực sự xử lý |
| Dịch vụ cung cấp | Biết họ làm gì thay mặt processor |
| Loại dữ liệu và nhóm chủ thể | Nhận diện mức rủi ro |
| Khu vực xử lý và truy cập | Đánh giá luồng dữ liệu và chuyển quốc tế |
| Biện pháp bảo vệ chính | Xác minh kiểm soát |
| Ngày bắt đầu/ngừng và phiên bản danh sách | Truy vết thay đổi |
| Cơ chế thông báo/phản đối | Bảo đảm controller có thể ra quyết định |

Danh sách **không** nên chỉ ghi “nhà cung cấp toàn cầu” hoặc “đối tác được tin cậy”, vì không đủ để biết dữ liệu đang được xử lý ở đâu.

### 8.2. Nghĩa vụ phải được truyền xuống chuỗi

Theo GDPR Điều 28(4), processor phải áp đặt cho subprocessor nghĩa vụ bảo vệ dữ liệu tương ứng về bản chất với nghĩa vụ của mình đối với controller, thông qua hợp đồng hoặc văn bản phù hợp. Processor ban đầu vẫn có trách nhiệm đối với controller về việc subprocessor không thực hiện nghĩa vụ theo cơ chế đó.

Về vận hành, B không thể chỉ nói “C bị sự cố nên không thuộc trách nhiệm chúng tôi”. B cần có khả năng lấy thông tin từ C, hỗ trợ A điều tra, xử lý yêu cầu xóa và chứng minh các điều kiện giao phó dữ liệu đã được đáp ứng.

### 8.3. Thay đổi subprocessor

Giả sử B chuyển từ dịch vụ lưu trữ C sang D. Đây có thể là thay đổi đáng kể nếu ảnh hưởng nơi xử lý, biện pháp bảo vệ, quốc gia tiếp nhận hoặc khả năng thực hiện quyền. Quy trình cần có **thông báo, rà soát, ghi nhận quyết định, cập nhật bản đồ dữ liệu và phương án chuyển/xóa dữ liệu ở C**.

Không coi việc đổi máy chủ hoặc thêm SDK là hoạt động hoàn toàn nội bộ khi nó thực sự đưa dữ liệu cá nhân cho một bên mới.

## 9. Bảo vệ dữ liệu theo Privacy by Design và Privacy by Default

Dù quyết định mục đích nằm ở controller, processor vẫn có thể và cần thiết kế dịch vụ giúp controller **thực thi quyền riêng tư trên thực tế**. Điều này đặc biệt quan trọng khi hạ tầng phức tạp và dữ liệu nằm trong nhiều bản sao.

### 9.1. Hạn chế dữ liệu và giới hạn mục đích

Các câu hỏi cho nhà cung cấp:

- API có **bắt buộc** gửi số điện thoại, ngày sinh hoặc vị trí khi tính năng không cần?
- Có thể dùng mã nội bộ thay cho email làm khóa xử lý không?
- Có thể cấu hình bỏ dữ liệu nhạy cảm khỏi log và dữ liệu chẩn đoán không?
- Khi tắt tính năng, hệ thống có dừng thu thập dữ liệu gắn với tính năng đó không?
- Nhà cung cấp có tự tạo thêm hồ sơ người dùng hoặc dữ liệu suy luận cho mục đích riêng không?

**Ví dụ:** Một công cụ gửi thông báo hoàn thành bài học chỉ cần địa chỉ gửi và nội dung thông báo. Gửi kèm toàn bộ hồ sơ học viên, lịch sử học và sức khỏe vào payload để “tiện debug” là dấu hiệu thu thập và chia sẻ quá mức.

### 9.2. Mặc định hạn chế truy cập

Một dịch vụ processor nên hỗ trợ:

1. Chỉ tài khoản và vai trò được phép mới thấy dữ liệu cá nhân.
2. Quyền truy cập được cấp theo nhiệm vụ và có thể thu hồi.
3. Truy cập quản trị đặc quyền cần được kiểm soát, ghi nhận và rà soát.
4. Tách dữ liệu giữa các khách hàng (*tenant isolation*) nếu dịch vụ có nhiều khách hàng.
5. Bản sao, báo cáo, tìm kiếm, log và công cụ xuất dữ liệu chịu các kiểm soát tương ứng.
6. Tài khoản thử nghiệm, dữ liệu demo và môi trường phát triển không mặc định dùng dữ liệu cá nhân thật.

### 9.3. Kiểm soát kỹ thuật tối thiểu theo rủi ro

| Rủi ro | Biện pháp thường xem xét | Bằng chứng kiểm tra |
| --- | --- | --- |
| Nhân sự B xem thông tin không có nhiệm vụ | IAM, RBAC/ABAC, truy cập theo thời hạn, giám sát | Danh sách quyền, kết quả rà soát và nhật ký |
| Lộ dữ liệu khi truyền hoặc lưu | Mã hóa, bảo vệ khóa, cấu hình kênh kết nối | Kiến trúc, cấu hình và kiểm thử liên quan |
| Trộn dữ liệu giữa khách hàng | Tách tenant, kiểm soát truy vấn và kiểm thử | Kiểm thử truy cập chéo tenant |
| Lộ dữ liệu qua log | Lọc/che trường nhạy cảm, hạn chế log và thời hạn lưu | Mẫu log kiểm tra, cấu hình và quy trình |
| Mất dữ liệu hoặc phục hồi sai | Sao lưu, thử khôi phục, kiểm soát bản sao | Kết quả thử khôi phục, cơ chế lưu giữ |
| Lộ qua nhà cung cấp phụ | Thẩm định, hợp đồng, giám sát và giới hạn luồng | Danh sách subprocessor, báo cáo tuân thủ |
| Dữ liệu còn tồn tại sau yêu cầu xóa | Workflow xóa, lịch lưu giữ và xác nhận | Hồ sơ xóa, kiểm tra hệ thống phụ |
| Dữ liệu bị sử dụng để huấn luyện AI trái phạm vi | Giới hạn dịch vụ/điều khoản và cấu hình | DPA, thiết lập, nhật ký hoặc chứng cứ hợp lệ |

**Bảo mật và privacy liên quan nhưng không đồng nhất.** Một hệ thống bảo mật mạnh vẫn có thể xử lý quá nhiều dữ liệu, dùng sai mục đích hoặc giữ lâu hơn cần thiết.

## 10. Processor và quyền của chủ thể dữ liệu

Các quyền có thể bao gồm được thông tin, truy cập, chỉnh sửa, xóa, hạn chế xử lý, phản đối hoặc các quyền khác tùy pháp luật. Trong quan hệ controller–processor, controller thường quản lý cơ sở và quyết định đáp ứng các yêu cầu, còn processor **phải có quy trình hỗ trợ cần thiết** theo nghĩa vụ và chỉ dẫn áp dụng.

### 10.1. Ví dụ: người học yêu cầu xóa dữ liệu

~~~mermaid
flowchart TD
    A[Người học gửi yêu cầu] --> B[Controller tiếp nhận và xác minh phù hợp]
    B --> C[Controller xác định phạm vi, căn cứ và ngoại lệ]
    C --> D[Chỉ dẫn xử lý gửi processor]
    D --> E[Processor tìm bản ghi, bản sao và subprocessor liên quan]
    E --> F[Thực hiện xóa, hạn chế hoặc lưu giữ ngoại lệ hợp lệ]
    F --> G[Processor xác nhận kết quả và trường hợp chưa thể hoàn tất]
    G --> H[Controller phản hồi người học và lưu hồ sơ]
~~~

Cần đặc biệt chú ý:

- Processor không tự ý tiết lộ dữ liệu cho một người gửi email nhận là chủ tài khoản khi chưa có cơ chế xác minh và thẩm quyền phù hợp.
- Nếu người học gửi yêu cầu trực tiếp đến processor, processor cần **chuyển hoặc xử lý theo quy trình đã được xác định**, không mặc nhiên quyết định thay controller.
- Một yêu cầu có thể liên quan đến **kho chính, bộ nhớ đệm, search index, nhật ký, dữ liệu phân tích, bản xuất, sao lưu và các subprocessor**.
- Những ngoại lệ liên quan nghĩa vụ lưu giữ hoặc các quyền không tuyệt đối phải được quyết định theo pháp luật và phân vai rõ.
- Khi processor báo “đã xóa”, cần hiểu chính xác **đã xóa nơi nào, dữ liệu nào, khi nào và điều gì còn lại theo chính sách hợp lệ**.

### 10.2. Chuẩn bị hệ thống để trả lời yêu cầu

Một processor vận hành tốt nên có khả năng:

- Tìm toàn bộ bản ghi liên quan đến định danh được controller cung cấp.
- Truy xuất, chỉnh sửa, hạn chế hoặc xóa theo phạm vi chỉ dẫn được phép.
- Hỗ trợ định dạng xuất dữ liệu phù hợp khi cần.
- Tìm và điều phối việc xử lý với các subprocessor liên quan.
- Báo cáo trạng thái và ngoại lệ có thể kiểm chứng.
- Giới hạn việc truy cập thông tin trong hồ sơ xử lý yêu cầu.

Nếu B phải cần nhiều tuần để xác định dữ liệu nằm ở đâu, lời hứa về khả năng thực thi quyền trong DPA chưa phản ánh thiết kế thực tế.

## 11. Processor trong quản lý lưu giữ và xóa dữ liệu

Controller thường xác định **mục đích và chính sách lưu giữ** theo luật áp dụng; processor triển khai các cơ chế đáp ứng chỉ dẫn và những nghĩa vụ lưu trữ riêng hợp lệ nếu có.

### 11.1. Phải xét toàn bộ vòng đời

| Giai đoạn | Vai trò controller | Vai trò processor |
| --- | --- | --- |
| Thu thập | Chọn mục đích, loại dữ liệu và cách thông báo/cơ sở xử lý | Chỉ nhận/thu thập dữ liệu trong phạm vi dịch vụ và chỉ dẫn |
| Sử dụng | Quyết định hoạt động được phép và điều kiện áp dụng | Thực hiện thao tác được giao, không tự mở rộng mục đích |
| Chia sẻ | Phê duyệt bên nhận và điều kiện chia sẻ phù hợp | Kiểm soát subprocessor, luồng và chứng cứ ủy quyền |
| Lưu giữ | Xác định thời hạn/tiêu chí theo mục đích và luật | Cung cấp TTL, lịch xóa, thông tin bản sao và bảo đảm vận hành |
| Thực hiện quyền | Đánh giá yêu cầu và chỉ dẫn hoạt động thích hợp | Tra cứu, xuất, hạn chế, xóa, xác nhận kết quả |
| Sự cố | Đánh giá tác động và thực hiện nghĩa vụ controller | Phát hiện, cô lập, báo cáo, hỗ trợ điều tra |
| Kết thúc dịch vụ | Chọn trả lại/xóa theo điều kiện hợp lệ | Thực hiện, điều phối subprocessor, cung cấp bằng chứng |

Bảng thể hiện vai trò điển hình. Pháp luật có thể đặt **nghĩa vụ trực tiếp** lên processor; không được đọc bảng như cách miễn trách nhiệm của processor.

### 11.2. Kết thúc hợp đồng

Theo GDPR Điều 28(3)(g), processor phải, theo lựa chọn của controller, **xóa hoặc trả lại dữ liệu cá nhân sau khi kết thúc dịch vụ**, đồng thời xóa các bản sao, trừ trường hợp luật yêu cầu tiếp tục lưu trữ. DPA cần nêu cách triển khai và xử lý các ngoại lệ.

Các câu hỏi thực tế:

1. Dữ liệu được trả lại theo định dạng nào, qua kênh nào và có kiểm tra tính toàn vẹn không?
2. Controller cần bao lâu để chuyển dịch vụ hoặc khôi phục dữ liệu?
3. Trong thời gian chuyển dịch, processor có tiếp tục xử lý dữ liệu và theo mục đích nào?
4. Xóa kho sản phẩm, bản sao, log, cache, bản xuất và dữ liệu ở subprocessor ra sao?
5. Bản sao lưu có vòng đời và cơ chế ngăn tái đưa dữ liệu bị xóa vào sử dụng như thế nào?
6. Thông tin nào phải giữ theo luật, bên nào xác định, giữ trong bao lâu và giới hạn mục đích thế nào?
7. Bằng chứng hoàn tất trả lại/xóa gồm những gì?

Không nên hứa “xóa mọi bản sao tức thì” nếu kiến trúc sao lưu chưa cho phép thực hiện. Thỏa thuận phải **minh bạch và kiểm chứng được**, nêu cơ chế quản lý bản sao trong thời gian tồn tại hợp lệ.

## 12. Xử lý sự cố và nghĩa vụ thông báo

Giả sử một tài khoản quản trị của processor B bị truy cập trái phép và dữ liệu của người học do A kiểm soát có nguy cơ bị lộ. Việc phân vai rõ trước sự cố giúp giảm thời gian xác định trách nhiệm và chặn tác động.

Theo **GDPR Điều 33(2)**, processor phải thông báo cho controller **không chậm trễ vô lý** sau khi biết được một sự cố vi phạm dữ liệu cá nhân. Nghĩa vụ thông báo tiếp theo của controller đối với cơ quan chức năng hoặc cá nhân phụ thuộc các điều kiện pháp lý tương ứng. Thỏa thuận dịch vụ thường cần thời hạn và kênh thông báo đủ sớm để controller thực hiện nghĩa vụ; **không mặc định một thời hạn cố định áp dụng cho mọi quốc gia**.

### 12.1. Dòng xử lý minh họa

~~~mermaid
flowchart LR
    A[Processor phát hiện dấu hiệu sự cố] --> B[Cô lập, giữ chứng cứ, phân loại]
    B --> C[Thông báo controller qua kênh đã thống nhất]
    C --> D[Phối hợp xác định dữ liệu, cá nhân và bên liên quan]
    D --> E[Controller đánh giá nghĩa vụ thông báo và biện pháp bảo vệ cá nhân]
    E --> F[Khắc phục, kiểm chứng và báo cáo hậu kiểm]
~~~

Thông báo sự cố từ processor nên cung cấp những gì **đã biết**, đồng thời tiếp tục cập nhật khi có thông tin mới:

- Dịch vụ và thời điểm phát hiện; phạm vi sự cố đang điều tra.
- Loại dữ liệu, nhóm chủ thể và hệ thống có khả năng ảnh hưởng.
- Khả năng đọc/chiếm đoạt dữ liệu; quốc gia hoặc nhà cung cấp liên quan nếu biết.
- Biện pháp cô lập đã thực hiện; rủi ro chưa được kiểm soát.
- Đầu mối liên hệ, cách cập nhật và nhu cầu phối hợp.
- Chứng cứ phù hợp để controller đánh giá thông báo và hỗ trợ cá nhân.

Không đợi “điều tra xong hoàn toàn” mới thông báo nếu điều đó làm chậm nghĩa vụ áp dụng. Mặt khác, **không suy đoán hoặc tuyên bố chắc chắn những điều chưa xác minh**.

### 12.2. Trách nhiệm sau sự cố

Processor cần kiểm tra nguyên nhân và biện pháp khắc phục: sai phân quyền, cấu hình công khai, lộ bí mật truy cập, dữ liệu bị ghi log, xâm nhập subprocessor hoặc lỗi phân tách khách hàng. Controller đánh giá hậu quả đối với cá nhân và quyết định các bước thuộc trách nhiệm của mình.

Sự phối hợp cần dựa trên **chứng cứ kỹ thuật**, thay vì chỉ trao đổi câu “đã khắc phục”. Ví dụ: cấu hình trước/sau, log truy cập liên quan, phạm vi dữ liệu, cách vô hiệu hóa khóa, kết quả kiểm tra khôi phục và đánh giá nguy cơ còn lại.

## 13. Chuyển dữ liệu xuyên biên giới và vị trí xử lý

Khi sử dụng processor ở quốc gia khác, dữ liệu có thể được lưu ở một nước nhưng được **truy cập, vận hành, sao lưu hoặc hỗ trợ từ nước khác**. Một nhà cung cấp “có datacenter trong nước” chưa đủ chứng minh toàn bộ quy trình xử lý chỉ diễn ra trong nước.

Để kiểm soát, cần lập bản đồ:

- Nơi lưu dữ liệu chính, sao lưu, nhật ký và kho phân tích.
- Địa điểm đội hỗ trợ và nhân viên quản trị có thể truy cập.
- Quốc gia của subprocessor và luồng chuyển dữ liệu liên quan.
- Khả năng tự động chuyển vùng khi khắc phục sự cố hoặc khôi phục.
- Điều kiện về chuyển dữ liệu, cơ chế bảo vệ, hồ sơ hoặc thủ tục bổ sung theo luật áp dụng.

Dưới GDPR, các quy định về **chuyển dữ liệu ra ngoài EEA** có thể áp dụng tùy cấu trúc chuyển và điều kiện thực tế, bên cạnh quy tắc controller–processor. Các hệ thống pháp luật khác có các điều kiện và thủ tục riêng.

**Ví dụ:** B quảng cáo “lưu dữ liệu tại khu vực X”, nhưng hệ thống giám sát lỗi gửi payload chứa email và mã học viên đến một nền tảng ở khu vực Y. Luồng giám sát này cũng cần được xem xét trong inventory, hợp đồng, phân quyền, lưu giữ và đánh giá chuyển dữ liệu.

## 14. Vai trò processor đối với PIA/DPIA

**Privacy Impact Assessment (PIA)** và, trong trường hợp pháp luật liên quan quy định, **Data Protection Impact Assessment (DPIA)** xem xét ảnh hưởng của hoạt động xử lý đối với cá nhân, sự cần thiết và tương xứng, cùng rủi ro và biện pháp giảm thiểu.

Controller thường quyết định mục đích và dẫn dắt đánh giá. Processor cần **hỗ trợ bằng những thông tin mình có** về dịch vụ và hoạt động xử lý. Theo GDPR Điều 28(3)(f), processor có nghĩa vụ trợ giúp controller trong việc đáp ứng các nghĩa vụ nhất định, bao gồm đánh giá tác động, trong phạm vi được quy định và xét bản chất xử lý, thông tin sẵn có.

### 14.1. Thông tin processor nên cung cấp

| Nội dung | Vì sao cần cho đánh giá tác động? |
| --- | --- |
| Sơ đồ dòng dữ liệu, hệ thống, bản sao và API | Xác định toàn bộ điểm dữ liệu đi qua |
| Loại dữ liệu và nhóm người liên quan | Nhận diện dữ liệu nhạy cảm, trẻ em hoặc phạm vi rộng |
| Nhân sự, vai trò và vị trí truy cập | Đánh giá rủi ro truy cập trái phép |
| Danh sách subprocessor, vùng lưu/truy cập | Đánh giá rủi ro chuỗi cung ứng và chuyển dữ liệu |
| Thời hạn thực tế và cơ chế xóa | Kiểm tra khả năng tuân thủ chính sách lưu giữ |
| Kết quả kiểm tra bảo mật và quy trình sự cố | Chứng minh mức kiểm soát |
| Phân tích dữ liệu tự động hoặc AI | Phát hiện suy luận ngoài mục đích và xử lý thứ cấp |
| Những giới hạn kỹ thuật của sản phẩm | Phân biệt cam kết với khả năng hiện thực |

Những câu hỏi cần báo động sớm: processor muốn **tự huấn luyện AI bằng dữ liệu khách hàng**, processor không có khả năng xóa bản sao ở bên xử lý phụ, hoặc kiến trúc mới khiến cá nhân bị theo dõi nhiều hơn. Đây có thể là thay đổi phải đánh giá lại trước khi chấp thuận.

## 15. Kiểm tra và chứng minh tuân thủ

Một processor đáng tin cậy phải chứng minh **điều gì đã được xử lý, theo chỉ dẫn nào, bởi ai, trong hệ thống nào và các kiểm soát có hiệu lực ra sao**. Hồ sơ chính sách là cần thiết, nhưng không thay thế phép kiểm tra thực tế.

### 15.1. Bộ bằng chứng thường cần

| Chủ đề | Bằng chứng minh họa |
| --- | --- |
| Vai trò và phạm vi | Hợp đồng dịch vụ, DPA, sơ đồ hoạt động xử lý |
| Chỉ dẫn | Cấu hình được phê duyệt, yêu cầu dịch vụ, nhật ký thay đổi |
| Bên xử lý phụ | Danh sách hiện hành, ủy quyền, cơ chế thông báo và hợp đồng |
| An toàn thông tin | Mô hình phân quyền, kết quả rà soát, nhật ký và kiểm thử |
| Thực hiện quyền | Quy trình tiếp nhận/điều phối, báo cáo truy xuất và xóa |
| Lưu giữ/xóa | Lịch lưu giữ, cơ chế TTL, trạng thái xóa, xử lý bản sao |
| Sự cố | Quy trình, bằng chứng diễn tập, log thông báo và báo cáo hậu kiểm |
| Chuyển dữ liệu | Vùng xử lý, luồng truy cập và tài liệu cơ chế bảo vệ áp dụng |
| Kết thúc hợp đồng | Biên bản trả dữ liệu, xác nhận xóa và ngoại lệ lưu hợp lệ |

Các báo cáo kiểm toán độc lập hoặc chứng nhận an toàn thông tin có thể hỗ trợ đánh giá, nhưng **không tự động chứng minh mọi điều khoản privacy đã được tuân thủ**. Phải kiểm tra **phạm vi báo cáo, thời kỳ áp dụng, hệ thống nằm trong đánh giá và những ngoại lệ**.

### 15.2. Quyền kiểm tra và giám sát

Trong GDPR Điều 28(3)(h), processor phải cung cấp thông tin cần thiết để chứng minh tuân thủ các nghĩa vụ tại Điều 28 và cho phép/đóng góp vào hoạt động kiểm tra, kể cả thanh tra, theo phạm vi điều khoản. Cách triển khai thực tế cần được thỏa thuận phù hợp với rủi ro, bảo mật và quyền lợi hợp pháp của các bên.

Đối với controller sử dụng nhiều processor, có thể áp dụng giám sát theo mức độ rủi ro:

- Dữ liệu ít nhạy cảm, phạm vi nhỏ: rà soát phạm vi dịch vụ, DPA, cấu hình và hồ sơ chuẩn.
- Dữ liệu nhạy cảm hoặc quy mô lớn: kiểm tra sâu hơn về phân quyền, subprocessor, kiểm soát và bằng chứng kiểm thử.
- Đổi mục đích, sự cố nghiêm trọng hoặc thay nhà cung cấp: đánh giá lại tập trung vào thay đổi và rủi ro mới.

## 16. Tình huống xuyên suốt: nền tảng học và ba nhà cung cấp

### 16.1. Bối cảnh

Nền tảng học trực tuyến **Học Mở** quản lý tài khoản và tiến độ học của người dùng. Học Mở thuê:

- **CloudStore** để lưu cơ sở dữ liệu và bản sao lưu.
- **MailFlow** để gửi thông báo hoàn thành bài.
- **InsightKit** để phân tích sự kiện sử dụng, với cấu hình có thể bật tính năng dùng dữ liệu khách hàng để cải thiện mô hình dự đoán chung.

Tên tổ chức trong ví dụ đều là giả định.

### 16.2. Phân loại từng luồng

| Luồng | Mục đích | Vai trò cần đánh giá | Quyết định privacy |
| --- | --- | --- | --- |
| Học Mở → CloudStore | Lưu tài khoản và tiến độ | Học Mở có thể là controller, CloudStore là processor | Giới hạn vùng lưu, phân quyền, sao lưu và xóa |
| Học Mở → MailFlow | Gửi thông báo theo chỉ dẫn | MailFlow có thể là processor của Học Mở | Chỉ gửi email và nội dung cần thiết; giới hạn log |
| Học Mở → InsightKit | Thống kê sự kiện đã xác định | InsightKit có thể là processor nếu chỉ làm theo chỉ dẫn | Kiểm tra payload, cơ sở xử lý, thời hạn, bên nhận |
| InsightKit tự dùng dữ liệu để huấn luyện mô hình chung | Phát triển sản phẩm riêng của InsightKit | Cần đánh giá vai trò controller đối với hoạt động riêng | Không tự cho phép; xem căn cứ, thông báo, hợp đồng và quyền cá nhân |
| CloudStore → hạ tầng lưu trữ phụ | Cung cấp lưu trữ cho Học Mở | Có thể là subprocessor của CloudStore | Kiểm tra ủy quyền và nghĩa vụ truyền xuống |

**Điểm mấu chốt:** Hợp đồng ghi “InsightKit là processor” **không giải quyết được** mục đích tự huấn luyện mô hình. Phải xem hoạt động thực tế và điều khoản dữ liệu: có cho phép dùng lại không, ai quyết định, dữ liệu gì được dùng, và người học đã được thông báo/được bảo vệ ra sao.

### 16.3. Kiểm tra thiết kế

Một nhóm triển khai có thể đặt các yêu cầu:

1. **CloudStore:** có API xóa theo mã người học; có tài liệu về thời hạn bản sao lưu; nhật ký truy cập quản trị và kiểm thử tách tenant.
2. **MailFlow:** payload không chứa điểm học tập chi tiết khi chỉ gửi email xác nhận; không duy trì danh sách tiếp thị độc lập nếu chưa có căn cứ và yêu cầu phù hợp.
3. **InsightKit:** danh mục sự kiện được duyệt; lọc email và dữ liệu nhạy cảm nếu không cần; cấu hình ngăn dùng dữ liệu cho mục đích riêng khi chưa được phép; chính sách lưu giữ theo mục đích.
4. **Học Mở:** cập nhật thông báo minh bạch, data inventory, sơ đồ bên nhận, DPA, thời hạn lưu và quy trình thực hiện quyền.
5. **Mọi bên:** cơ chế sự cố, quản lý nhà xử lý phụ, báo cáo hoạt động, hỗ trợ xóa và phương án kết thúc dịch vụ.

### 16.4. Kiểm tra tình huống xóa tài khoản

Người học X yêu cầu xóa tài khoản. Học Mở đã xóa tài khoản khỏi ứng dụng nhưng InsightKit vẫn có mã người dùng và sự kiện học trong kho phân tích; MailFlow còn log nội dung thông báo.

Kết luận: **xóa ở sản phẩm chưa đủ**. Controller cần xác định phạm vi và ngoại lệ hợp lệ rồi chỉ dẫn processor. Các processor phải tìm, xử lý và báo lại những dữ liệu nằm trong dịch vụ cũng như subprocessor liên quan. Kết quả cuối cùng cần phản ánh **cái gì đã xóa, cái gì còn được giữ hợp lệ, vì sao và khi nào xử lý tiếp**.

## 17. Ma trận phối hợp dùng trong triển khai

Một ma trận RACI là công cụ để tránh nhầm giữa **người ra quyết định** và **người thực hiện**. Bảng sau chỉ là ví dụ quản trị: trách nhiệm pháp lý cuối cùng phải kiểm tra theo luật và vai trò thực tế.

| Công việc | Controller | Processor | Subprocessor |
| --- | --- | --- | --- |
| Chọn mục đích xử lý | Quyết định và chịu trách nhiệm | Thực hiện theo phạm vi được giao | Không tự quyết mục đích chính |
| Xác định căn cứ pháp lý của hoạt động | Đánh giá và lưu bằng chứng | Cung cấp thông tin, hỗ trợ phù hợp | Cung cấp thông tin qua processor |
| Lập thông báo cho chủ thể dữ liệu | Quyết định nội dung phù hợp | Cung cấp chi tiết luồng xử lý và bên nhận | Cung cấp thông tin cần thiết |
| Thiết kế phân quyền, mã hóa, sao lưu | Đặt yêu cầu và giám sát | Thiết kế/triển khai trong dịch vụ | Triển khai trong phần việc được giao |
| Tuyển chọn subprocessor | Thiết lập cơ chế ủy quyền/kiểm soát | Đề xuất, xin phép, ký kết và giám sát | Tuân thủ nghĩa vụ tương ứng |
| Xử lý yêu cầu truy cập/xóa | Đánh giá, chỉ dẫn và phản hồi | Tìm, thao tác và xác nhận theo phạm vi | Hỗ trợ qua processor |
| Phát hiện và điều tra sự cố | Phối hợp, đánh giá nghĩa vụ chung | Cô lập, báo sớm, điều tra phần dịch vụ | Báo và hỗ trợ processor |
| Đánh giá tác động | Chủ trì khi có nghĩa vụ/cần thiết | Cung cấp dữ liệu kỹ thuật và biện pháp | Cung cấp thông tin liên quan |
| Kết thúc dịch vụ | Chọn phương án trả/xóa phù hợp | Thực hiện, ghi bằng chứng | Hoàn thành nghĩa vụ được truyền xuống |

RACI nội bộ có thể tách thêm nhóm sản phẩm, pháp chế, privacy, bảo mật, mua sắm và vận hành. Bất kỳ công việc nào có nhiều người thực hiện cũng cần **một đầu mối phê duyệt và một nơi lưu quyết định**.

## 18. Các hiểu lầm phổ biến về processor

| Nhận định sai | Cách hiểu phù hợp |
| --- | --- |
| “Tổ chức ký hợp đồng thuê ngoài nào cũng là processor.” | Vai trò phụ thuộc quyền quyết định mục đích/phương tiện của từng hoạt động. |
| “Processor có thể làm gì với dữ liệu miễn đáp ứng SLA.” | Processor bị giới hạn bởi chỉ dẫn và nghĩa vụ áp dụng; SLA không cho phép mục đích mới. |
| “Controller chịu hết trách nhiệm, processor không có nghĩa vụ trực tiếp.” | Processor có thể có nghĩa vụ pháp lý riêng về bảo mật, hỗ trợ, subprocessor, sự cố và nhiều vấn đề khác. |
| “Processor mã hóa dữ liệu nên không xử lý dữ liệu cá nhân.” | Lưu trữ, truyền và quản lý dữ liệu mã hóa vẫn có thể là xử lý dữ liệu cá nhân. |
| “Processor thuê subprocessor không cần báo controller.” | Trong GDPR có cơ chế ủy quyền trước và thông báo thay đổi phù hợp. |
| “Nhà cung cấp được tự động dùng dữ liệu để đào tạo AI.” | Dùng dữ liệu cho mục đích riêng phải được đánh giá riêng về vai trò và tính hợp pháp. |
| “Có DPA là mọi hoạt động đã hợp lệ.” | DPA không thay thế cơ sở xử lý, thông báo, tính cần thiết, kiểm soát thực tế và các nghĩa vụ khác. |
| “Cứ chuyển dữ liệu ra nước ngoài là trái luật.” | Phải kiểm tra phạm vi, điều kiện và cơ chế chuyển dữ liệu theo luật áp dụng. |
| “Xóa khỏi dashboard là đã xóa khỏi processor.” | Dữ liệu có thể còn trong cache, log, sao lưu, hệ thống phân tích hoặc subprocessor. |
| “Processor chỉ có thể là công ty bên ngoài.” | Vai trò phụ thuộc cấu trúc và quy định; nhân viên nội bộ thường là người dưới quyền, nhưng nhà cung cấp dịch vụ là processor khi đáp ứng tiêu chí. |

## 19. Checklist đánh giá processor trước khi sử dụng

Dùng checklist dưới đây khi ký hợp đồng mới, thêm nhà cung cấp, đổi phạm vi xử lý hoặc thực hiện kiểm tra định kỳ. Một mục chưa xác định được là vấn đề cần làm rõ với bên phụ trách.

### A. Phân loại vai trò và phạm vi

- [ ] Đã xác định rõ controller, processor và những hoạt động có vai trò khác.
- [ ] Đã ghi **mục đích, bản chất xử lý, nhóm chủ thể, loại dữ liệu và thời hạn**.
- [ ] Đã có sơ đồ luồng dữ liệu, API, log, bản sao và vị trí xử lý.
- [ ] Đã xác định processor có dùng dữ liệu cho mục đích riêng hay huấn luyện AI không.
- [ ] Đã đối chiếu nghĩa vụ pháp luật áp dụng với hoạt động thực tế.

### B. Chỉ dẫn và hợp đồng

- [ ] Đã có DPA/hợp đồng tương ứng khi cần và mô tả rõ phạm vi.
- [ ] Đã quy định kênh chỉ dẫn, người có quyền yêu cầu và quy trình xử lý chỉ dẫn bất thường.
- [ ] Đã có điều khoản bảo mật, biện pháp an toàn và chứng cứ kiểm tra.
- [ ] Đã có cơ chế trợ giúp thực hiện quyền, đánh giá tác động và xử lý sự cố.
- [ ] Đã định nghĩa cách trả lại/xóa dữ liệu và xử lý bản sao khi kết thúc.

### C. Bên xử lý phụ và chuyển dữ liệu

- [ ] Có danh sách subprocessor và cơ chế ủy quyền/thông báo thay đổi phù hợp.
- [ ] Có nghĩa vụ bảo vệ dữ liệu truyền xuống chuỗi nhà cung cấp.
- [ ] Đã đánh giá nơi lưu, nơi truy cập, sao lưu và chuyển dữ liệu quốc tế.
- [ ] Có cách lấy bằng chứng khi subprocessor gặp sự cố hoặc cần xóa dữ liệu.

### D. Kiểm soát vận hành

- [ ] Chỉ thu/nhận dữ liệu tối thiểu cho mục đích đã được phê duyệt.
- [ ] Có phân quyền, tách tenant khi cần, kiểm soát truy cập quản trị và nhật ký.
- [ ] Dữ liệu nhạy cảm không bị ghi vào log, môi trường thử nghiệm hoặc báo cáo ngoài phạm vi.
- [ ] Có khả năng tìm và xử lý dữ liệu theo yêu cầu quyền.
- [ ] Có lịch lưu giữ, quy trình xóa/bản sao lưu và bằng chứng thực hiện.
- [ ] Có cách thông báo sự cố nhanh chóng và diễn tập phối hợp.
- [ ] Có sự kiện kích hoạt đánh giá lại khi thêm mục đích, tính năng, AI, subprocessor hoặc vùng xử lý.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** A quyết định thu email người học để gửi xác nhận khóa học; B chỉ gửi email theo danh sách do A cung cấp. Vai trò điển hình của hai bên là gì?

**Gợi ý:** A thường là controller vì quyết định mục đích; B thường là processor cho hoạt động gửi email theo chỉ dẫn. Cần kiểm tra nếu B tự dùng email cho mục đích khác.

**Câu 2.** Một nhà cung cấp SaaS bảo “chúng tôi là processor trong mọi tình huống” nhưng tự dùng dữ liệu khách hàng để phát triển hồ sơ quảng cáo. Câu trả lời đó đã đủ chưa?

**Gợi ý:** Chưa. Phải phân tích hoạt động quảng cáo riêng, quyền quyết định mục đích và cơ sở hợp pháp tương ứng; hợp đồng gắn nhãn processor không tự quyết định vai trò.

**Câu 3.** B thuê C thực hiện một phần lưu trữ. B có thể bỏ qua việc phê duyệt của A nếu C đã có chứng chỉ an toàn thông tin không?

**Gợi ý:** Không nên suy luận như vậy. Theo GDPR Điều 28, phải có cơ chế ủy quyền trước thích hợp và nghĩa vụ truyền xuống subprocessor; chứng chỉ là một yếu tố đánh giá, không thay thế nghĩa vụ ủy quyền.

**Câu 4.** Khi một người học yêu cầu xóa tài khoản, B cần gửi toàn bộ dữ liệu cho người gửi yêu cầu trực tiếp hay không?

**Gợi ý:** Không mặc nhiên. Processor cần xác minh phạm vi thẩm quyền và xử lý theo quy trình, chỉ dẫn và nghĩa vụ áp dụng, đồng thời không tiết lộ dữ liệu cho người chưa được xác thực.

**Câu 5.** Đội vận hành B đã xóa dữ liệu trong CSDL chính nhưng còn thông tin định danh trong log và kho báo cáo. B có thể báo “đã xóa toàn bộ” không?

**Gợi ý:** Không. Cần xác định phạm vi xóa, thời hạn lưu, các ngoại lệ hợp lệ và xử lý tại những hệ thống liên quan trước khi đưa ra xác nhận có căn cứ.

**Câu 6.** Một processor cung cấp hạ tầng kỹ thuật, đồng thời tự chọn thuật toán mã hóa và lịch vá lỗi trong phạm vi hợp đồng. Điều đó có tự biến họ thành controller?

**Gợi ý:** Không. Cần xét ai quyết định mục đích và phương tiện thiết yếu; quyền lựa chọn phương tiện kỹ thuật không thiết yếu có thể nằm trong vai trò processor.

**Câu 7.** Nhà cung cấp đặt CSDL trong nước nhưng hỗ trợ từ xa tại nước khác. Có cần đánh giá thêm yếu tố địa lý không?

**Gợi ý:** Có. Cần xem quốc gia nơi dữ liệu được truy cập, chuyển, sao lưu và xử lý thực tế; kiểm tra quy định áp dụng chứ không chỉ địa chỉ trung tâm dữ liệu.

## 21. Bài tập tình huống tổng hợp

**Đề bài:** Một công ty đào tạo sử dụng nhà cung cấp SaaS để quản lý hồ sơ học viên, lưu tiến độ, gửi email và tạo dashboard phân tích. Nhà cung cấp SaaS thuê thêm dịch vụ lưu trữ và công cụ AI để tóm tắt yêu cầu hỗ trợ người học. Người học có thể nhập thông tin sức khỏe khi cần hỗ trợ. Hợp đồng hiện tại chỉ ghi “nhà cung cấp bảo mật thông tin khách hàng”.

Hãy chuẩn bị bản đánh giá ngắn gồm:

1. **Bản đồ vai trò theo từng hoạt động:** ai là controller, processor, subprocessor; hoạt động nào cần đánh giá vai trò controller độc lập?
2. **Bản đồ dữ liệu:** trường dữ liệu, loại dữ liệu có nguy cơ nhạy cảm, luồng API, log, backup, AI và vùng truy cập.
3. **DPA cần bổ sung:** mục đích, chỉ dẫn, loại dữ liệu, quyền của controller, bảo mật, ủy quyền subprocessor, hỗ trợ quyền, sự cố, đánh giá tác động, kiểm tra và kết thúc dịch vụ.
4. **Ba biện pháp giảm thu thập hoặc giảm chia sẻ:** ví dụ không gửi bệnh án cho AI nếu chỉ cần tóm tắt yêu cầu hỗ trợ dưới dạng không định danh.
5. **Quy trình thực hiện quyền:** khi người học yêu cầu truy cập hoặc xóa, ai xác minh, ra quyết định, thực hiện và xác nhận?
6. **Tình huống sự cố:** khi công cụ AI làm lộ bản tóm tắt có thông tin sức khỏe, tuyến báo cáo và bằng chứng kỹ thuật cần có.
7. **Điểm kích hoạt đánh giá lại:** nhà cung cấp đổi subprocessor, kích hoạt tính năng dùng dữ liệu để huấn luyện mô hình hoặc chuyển vùng lưu trữ.

**Tiêu chí đạt:** Không dựa vào nhãn “processor” để bỏ qua hoạt động dùng dữ liệu cho mục đích riêng; thể hiện quan hệ giữa mục đích, chỉ dẫn, hợp đồng và hệ thống thực tế; chỉ ra biện pháp bảo vệ vòng đời và chứng cứ có thể kiểm tra.

## 22. Ghi nhớ

Processor là **bên xử lý dữ liệu cá nhân thay mặt controller trong một hoạt động nhất định**. Vai trò được xác định bằng **quyền quyết định mục đích và phương tiện thiết yếu, quan hệ chỉ dẫn và cách xử lý thực tế**. Một tổ chức có thể là processor cho dữ liệu khách hàng và controller đối với dữ liệu khác hoặc mục đích riêng.

Để quản trị processor hiệu quả, cần có **thỏa thuận xử lý rõ ràng, chỉ dẫn được ghi nhận, kiểm soát subprocessor, Privacy by Design, khả năng thực hiện quyền của cá nhân, quy trình sự cố, thời hạn lưu giữ và xóa dữ liệu có thể xác minh**. Vai trò đúng trên giấy chỉ là điểm bắt đầu; mục tiêu cuối cùng là dữ liệu cá nhân được xử lý đúng mục đích và quyền riêng tư được bảo vệ trong toàn bộ chuỗi cung ứng.
