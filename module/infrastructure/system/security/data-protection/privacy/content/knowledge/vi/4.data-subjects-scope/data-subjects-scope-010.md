# Ma trận chủ thể, dữ liệu và trách nhiệm

**Chương:** Chủ thể và phạm vi dữ liệu  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, thực hiện quyền của chủ thể, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

Một tính năng có thể liên quan đồng thời đến học viên, người mua khóa học, nhân viên hỗ trợ và nhân sự của nhà cung cấp. Dữ liệu của họ đi qua website, API, cơ sở dữ liệu, kho phân tích, hệ thống email và bộ phận nghiệp vụ. Khi phát sinh yêu cầu xóa hoặc sự cố chia sẻ nhầm dữ liệu, câu hỏi “ai chịu trách nhiệm?” thường không có câu trả lời rõ ràng nếu nhóm chỉ giữ một bảng danh sách trường dữ liệu.

**Ma trận chủ thể, dữ liệu và trách nhiệm** là công cụ liên kết **ai có dữ liệu**, **thông tin nào**, **được xử lý như thế nào và vì mục đích gì**, **bên nào quyết định hoặc thực hiện**, cùng **người chịu trách nhiệm vận hành và kiểm soát**. Ma trận giúp biến các nguyên tắc Privacy by Design thành các quyết định có thể rà soát, thay đổi và chứng minh bằng hồ sơ.

> **Giới hạn áp dụng:** Bài học trình bày phương pháp thực hành, không mặc định một mẫu ma trận là đáp ứng mọi nghĩa vụ pháp lý. Khái niệm bên kiểm soát, bên xử lý, nghĩa vụ thông báo, căn cứ xử lý, thời hạn lưu và đánh giá tác động cần được xác định theo quy định thực sự áp dụng cho từng hoạt động, tổ chức và phạm vi lãnh thổ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích cấu trúc và giá trị của ma trận **chủ thể × dữ liệu × hoạt động xử lý × trách nhiệm**.
2. Phân biệt **vai trò pháp lý trong xử lý dữ liệu** với **vai trò quản lý công việc** như Owner, Responsible hoặc Accountable.
3. Thiết lập một dòng ma trận đủ thông tin để ra quyết định về mục đích, căn cứ, thu thập tối thiểu, bên nhận, lưu giữ và quyền của chủ thể.
4. Áp dụng ma trận cho dữ liệu người dùng, khách hàng, nhân viên và người liên hệ của đối tác trong hệ thống có nhiều nhà cung cấp.
5. Sử dụng ma trận để kiểm tra yêu cầu quyền riêng tư, đánh giá tác động, thay đổi tính năng và sự cố dữ liệu.

## 2. Ma trận giải quyết vấn đề gì?

Trong một hệ thống học trực tuyến, đội sản phẩm biết rằng bảng \`learning_events\` chứa \`learner_id\`, \`course_id\`, \`completed_at\`. Đội hạ tầng biết bảng đang ở một cụm cơ sở dữ liệu. Đội hỗ trợ biết khách hàng doanh nghiệp muốn xuất tiến độ học. Đội pháp chế biết quan hệ với khách hàng được điều chỉnh bằng một hợp đồng. Nhưng nếu không nối các thông tin ấy lại, tổ chức khó trả lời:

- Bản ghi tiến độ đang nói về **người nào**, có thể nhận diện họ ra sao?
- **Ai quyết định** mục đích thu thập và sử dụng tiến độ; ai chỉ vận hành theo chỉ dẫn?
- Đội hỗ trợ có được xem **điểm số từng người** hay chỉ được xem trạng thái khóa học?
- Có thể xuất dữ liệu sang kho phân tích, công cụ AI hoặc cho khách hàng doanh nghiệp không?
- Khi học viên yêu cầu truy cập, chỉnh sửa hoặc xóa dữ liệu, ai phối hợp và dữ liệu nằm ở đâu?
- Giữ dữ liệu đến khi nào; khi hết hạn thì hệ thống nào phải xóa, ai xác nhận?

Một ma trận được duy trì tốt tạo thành **bản đồ trách nhiệm cho từng hoạt động xử lý**, giúp tránh tình trạng các đội chỉ nhìn một phần của vòng đời dữ liệu.

### Ma trận không thay thế những hồ sơ khác

| Công cụ / tài liệu | Câu hỏi chính | Quan hệ với ma trận |
|---|---|---|
| **Danh mục dữ liệu (data inventory)** | Có loại dữ liệu nào, tồn tại ở đâu? | Cung cấp nguồn dữ liệu và vị trí lưu cho các dòng ma trận. |
| **Sơ đồ luồng dữ liệu (data flow diagram)** | Dữ liệu đi qua hệ thống và bên nhận nào? | Làm rõ nguồn, đích, chuyển giao, hệ thống phụ trợ. |
| **Hồ sơ hoạt động xử lý (RoPA)** | Tổ chức ghi nhận hoạt động xử lý theo cấu trúc nào? | Ma trận có thể hỗ trợ tạo hoặc đối chiếu RoPA khi pháp luật yêu cầu. |
| **Ma trận RACI** | Ai làm, ai chịu trách nhiệm cuối cùng về một công việc? | Làm rõ trách nhiệm nội bộ; không tự quyết định vai trò pháp lý của các tổ chức. |
| **PIA / DPIA** | Hoạt động có tác động, rủi ro gì đối với cá nhân và biện pháp giảm thiểu nào? | Dùng ma trận để xác định phạm vi, các bên liên quan và kiểm soát cần đánh giá. |
| **Chính sách và lịch lưu giữ** | Loại dữ liệu nào được giữ đến khi nào, vì sao? | Cung cấp quy tắc hết hạn và xóa cho từng hoạt động. |

Không cần sao chép cùng dữ liệu vào nhiều bảng theo cách khó đồng bộ. Có thể liên kết từng dòng ma trận tới hồ sơ nguồn bằng mã tham chiếu ổn định và chủ sở hữu dữ liệu rõ ràng.

## 3. Bốn trục cơ bản của ma trận

### Trục A — Chủ thể dữ liệu (WHO)

Chủ thể dữ liệu luôn là **cá nhân có dữ liệu được xử lý**, dù mối quan hệ nghiệp vụ có thể mang tên người dùng, khách hàng, nhân viên hay đối tác.

| Nhóm chủ thể | Phân nhóm cần tính đến | Ví dụ dữ liệu |
|---|---|---|
| **Người dùng** | Khách truy cập, người dùng thử, học viên, quản trị viên ứng dụng. | Cookie/ID phiên, email, tiến độ, kết quả học, log truy cập. |
| **Khách hàng cá nhân** | Người mua, người thanh toán, người yêu cầu hỗ trợ. | Liên hệ, giao dịch, chứng từ, yêu cầu hoàn tiền. |
| **Người thuộc khách hàng doanh nghiệp** | Học viên do doanh nghiệp cấp tài khoản, người quản trị, người liên hệ mua hàng. | Email công việc, lớp được phân công, tiến độ, quyền truy cập. |
| **Nhân sự nội bộ** | Ứng viên, nhân viên, người làm hợp đồng, nhân viên cũ. | Hồ sơ tuyển dụng, chấm công, tài khoản công việc, đánh giá, log. |
| **Người thuộc đối tác** | Người đại diện, kỹ thuật viên, người liên hệ hợp đồng, nhà thầu. | Thông tin liên hệ, danh tính tài khoản, nhật ký truy cập hệ thống. |
| **Người thứ ba có dữ liệu xuất hiện** | Người được nhắc tới trong ticket, người nhận email, người thân, người xuất hiện trong ảnh/tệp. | Tên, điện thoại, nội dung trao đổi hoặc hình ảnh do người khác cung cấp. |

**Điểm mấu chốt:** một người có thể đồng thời thuộc nhiều nhóm. Không tự gộp dữ liệu ở các ngữ cảnh này chỉ vì cùng email hoặc cùng mã cá nhân. Một doanh nghiệp khách hàng hay nhà cung cấp là **tổ chức**; người liên hệ của họ mới là cá nhân cần xác định quyền đối với dữ liệu của chính người đó.

### Trục B — Loại và nguồn dữ liệu (WHAT)

Cần phân loại dữ liệu theo **bản chất và khả năng liên kết với cá nhân**, không chỉ theo tên bảng:

| Loại dữ liệu | Ví dụ | Lưu ý khi ghi ma trận |
|---|---|---|
| **Định danh và liên hệ** | Tên, email, số điện thoại, mã tài khoản. | Ghi nhận khả năng nhận diện trực tiếp hoặc qua bảng ánh xạ. |
| **Giao dịch và hợp đồng** | Đơn hàng, gói dịch vụ, hóa đơn, trạng thái thanh toán. | Tách nghĩa vụ lưu chứng từ khỏi mục đích tiếp thị hoặc phân tích. |
| **Hành vi và sử dụng dịch vụ** | Trang truy cập, bài xem, thời gian học, sự kiện ứng dụng. | Xem ID thiết bị, cookie, log có thể liên kết với người hay không. |
| **Hiệu suất và đánh giá** | Điểm kiểm tra, đánh giá nhân viên, kết quả thi, dự đoán nguy cơ bỏ học. | Dữ liệu suy luận cũng có thể là dữ liệu cá nhân; chú ý rủi ro tác động đến người. |
| **Kỹ thuật và an toàn** | IP, user agent, session ID, nhật ký quản trị, dấu thời gian. | Log có thể chứa dữ liệu cá nhân và thông tin bí mật; giới hạn truy cập, lưu giữ. |
| **Có thể nhạy cảm** | Dữ liệu sức khỏe, sinh trắc, vị trí chính xác hoặc loại đặc thù theo luật áp dụng. | Xem điều kiện xử lý và biện pháp bảo vệ bổ sung; tránh suy luận một danh mục pháp lý chung cho mọi nơi. |
| **Dữ liệu dẫn xuất / tổng hợp** | Tỷ lệ hoàn thành, điểm rủi ro, báo cáo theo nhóm. | Kiểm tra kích thước nhóm, khả năng liên kết, tái nhận diện trước khi gọi là ẩn danh. |

Nên ghi **nguồn**: cá nhân tự cung cấp, hệ thống quan sát, khách hàng doanh nghiệp tải lên, nhà cung cấp chuyển đến hay mô hình suy luận. Nguồn ảnh hưởng tính minh bạch, tính chính xác và trách nhiệm đáp ứng yêu cầu về dữ liệu.

### Trục C — Hoạt động và mục đích (WHY / HOW)

Một nhóm dữ liệu có thể được dùng cho nhiều **hoạt động xử lý khác nhau**. Chẳng hạn email được dùng để xác thực, gửi hóa đơn, hỗ trợ tài khoản và nhận bản tin. Các mục đích này cần đánh giá riêng; sự tồn tại của email trong hệ thống không tạo quyền sử dụng tự do cho mục đích mới.

Ma trận nên xác định: **mục đích cụ thể**, hành động xử lý (thu thập, sử dụng, phân tích, chia sẻ, xóa...), căn cứ xử lý tương ứng, thông báo hoặc lựa chọn cần thiết, ranh giới sử dụng và thời hạn lưu theo mục đích. “Cải thiện trải nghiệm” chỉ là mô tả sơ bộ, cần làm rõ dữ liệu nào dùng để cải thiện phần nào, cho ai và bằng cách nào.

### Trục D — Trách nhiệm (WHO DECIDES / WHO ACTS)

Cần ghi trách nhiệm ở hai lớp **khác nhau nhưng liên quan**:

1. **Vai trò trong quan hệ xử lý dữ liệu:** tổ chức nào quyết định mục đích và phương thức thiết yếu (bên kiểm soát), tổ chức nào xử lý theo chỉ dẫn (bên xử lý), có hoạt động đồng kiểm soát hoặc kiểm soát độc lập không. Phân loại tùy hoạt động và luật áp dụng.
2. **Trách nhiệm thực hiện công việc:** đơn vị hoặc cá nhân nội bộ nào làm, phê duyệt, tư vấn, được thông báo; ai chịu trách nhiệm triển khai truy cập tối thiểu, xóa bản sao, xử lý yêu cầu và ứng phó sự cố.

**Không đồng nhất** “Data Owner” nội bộ, người giữ quyền tài khoản, quản trị viên tenant hay người đứng tên hợp đồng với **data controller**. Một bộ phận nội bộ có thể là Owner nghiệp vụ nhưng pháp nhân vận hành hoặc một bên khác mới là tổ chức quyết định mục đích xử lý theo quy định tương ứng.

## 4. Thiết kế cấu trúc ma trận có thể dùng trong dự án

Một dòng nên đại diện cho **một hoạt động xử lý đủ cụ thể**, trên **một nhóm chủ thể và một tập dữ liệu liên quan**, với **mục đích, bên chịu trách nhiệm và quy tắc quản lý** có thể đánh giá được. Nếu cùng dữ liệu được dùng cho hai mục đích với vai trò, bên nhận hoặc thời hạn khác nhau, nên tạo hai dòng hoặc liên kết sang hai hoạt động riêng.

### Các cột tối thiểu

| Cột | Ý nghĩa | Ví dụ |
|---|---|---|
| **Mã hoạt động** | Mã ổn định để truy vết thay đổi và liên kết các hồ sơ. | P-LEARN-01 |
| **Nhóm chủ thể / ngữ cảnh** | Dữ liệu nói về ai, trong quan hệ nào. | Học viên của khách hàng doanh nghiệp A. |
| **Dữ liệu / nguồn** | Loại trường, nguồn thu và định danh liên quan. | learner_id, course_id, trạng thái hoàn thành; nhận từ ứng dụng học. |
| **Mục đích / hoạt động** | Vì sao và cách xử lý. | Ghi nhận kết quả học theo chương trình được phân công. |
| **Căn cứ và thông báo** | Căn cứ cần được xác định, thông báo hoặc lựa chọn tương ứng. | Theo đánh giá pháp lý cho hoạt động; liên kết đến phiên bản thông báo. |
| **Vai trò các tổ chức** | Bên kiểm soát, xử lý, cùng kiểm soát hoặc kiểm soát độc lập theo từng hoạt động. | Xác định giữa A, nhà vận hành và nhà cung cấp hạ tầng. |
| **Owner / đơn vị thực hiện** | Đầu mối nghiệp vụ và kỹ thuật vận hành. | Product Learning / Backend / Privacy. |
| **Hệ thống và bên nhận** | Nguồn, nơi lưu, API, kho phân tích, nhà cung cấp được truy cập. | App → API → DB; chỉ xuất báo cáo theo quyền. |
| **Quy tắc truy cập** | Nhóm người nào có thể xem trường nào trong ngữ cảnh nào. | Người học; quản trị viên tenant theo phân quyền đã xác định. |
| **Lưu giữ / xóa** | Thời hạn hoặc tiêu chí, điểm bắt đầu, phương pháp và đầu mối thực thi. | Theo lịch lưu giữ áp dụng; dọn bản sao/kho phân tích khi đến hạn. |
| **Quyền / rủi ro / đánh giá** | Kênh yêu cầu của cá nhân, rủi ro và kết quả PIA/DPIA nếu cần. | Xác minh chủ thể, rà soát yêu cầu xóa, liên kết đánh giá tác động. |
| **Trạng thái / ngày rà soát** | Ai kiểm tra và khi nào nội dung còn hiệu lực. | Đã được Owner nghiệp vụ xác nhận; rà soát khi tích hợp nhà cung cấp mới. |

Không nên điền “có hợp đồng” ở cột **căn cứ** cho mọi dòng mà bỏ qua đánh giá quyền của cá nhân; hợp đồng với một tổ chức và căn cứ xử lý dữ liệu của từng người có thể đặt ra các câu hỏi riêng. Tương tự, cột lưu giữ phải đủ cụ thể để thực thi; “lưu theo nhu cầu” không giúp đội kỹ thuật xác định lúc cần xóa.

### Mức chi tiết phù hợp

**Quá rộng:** “Mọi người dùng — mọi dữ liệu — vận hành và cải thiện sản phẩm — toàn công ty”. Dòng này không kiểm soát được quyền truy cập hay rủi ro.

**Có thể hành động:** “Học viên B2B — mã học viên và tiến độ khóa được giao — hiển thị báo cáo tiến độ cho quản trị viên tenant — chỉ các bản ghi thuộc tenant và chương trình được ủy quyền — chính sách lưu và quyền theo thỏa thuận, luật và thiết kế đã xác định”.

Không cần tạo riêng một dòng cho từng cá nhân hay mỗi bản ghi học tập. Mục đích là phân loại ở **cấp hoạt động**, đủ rõ để quyết định và giám sát.

## 5. Ví dụ ma trận cho nền tảng học trực tuyến

Giả định hệ thống **LearnHub** bán khóa học cho người mua lẻ (B2C), cung cấp tài khoản đào tạo cho doanh nghiệp (B2B), có nhân viên hỗ trợ và sử dụng nhà cung cấp hạ tầng. Bảng dưới là bản **minh họa**, chưa kết luận vai trò pháp lý cho mọi triển khai; các bên cần chốt dựa trên sự phân chia quyền quyết định thực tế.

| Mã | Chủ thể | Dữ liệu chính | Hoạt động và mục đích | Vai trò / đầu mối cần chốt | Truy cập / lưu giữ / lưu ý |
|---|---|---|---|---|---|
| **LH-01** | Khách truy cập | Cookie ID, IP, sự kiện trang | Đo tải và bảo vệ website | LearnHub xác định mục đích; đội Web/Security thực hiện; rà soát công cụ theo dõi bên ngoài. | Giới hạn log, cookie; làm rõ thông báo và lựa chọn khi cần; thời hạn riêng theo mục đích. |
| **LH-02** | Người mua cá nhân | Tên, email, mã đơn, trạng thái thanh toán | Xử lý mua khóa học, hỗ trợ giao dịch | Nhóm Commerce chịu trách nhiệm nghiệp vụ; xác định vai trò đơn vị thanh toán. | Chỉ Finance/Support có quyền cần thiết; chứng từ có thời hạn theo nghĩa vụ liên quan. |
| **LH-03** | Người mua cá nhân | Email và lựa chọn nhận tin | Gửi bản tin khóa học | Marketing là đầu mối; đánh giá căn cứ xử lý và nhà cung cấp email. | Tách lựa chọn tiếp thị khỏi nghĩa vụ tài khoản; hỗ trợ dừng nhận tin và quy tắc xóa. |
| **LH-04** | Học viên B2B | ID học viên, khóa được giao, tiến độ | Cung cấp khóa và ghi nhận hoàn thành cho chương trình của doanh nghiệp | Xác định rõ vai trò giữa doanh nghiệp và LearnHub theo hoạt động; Product Learning vận hành. | Quyền tenant; báo cáo đúng phạm vi được phép; lưu theo chính sách/thỏa thuận áp dụng. |
| **LH-05** | Học viên B2B | Tiến độ, điểm, trạng thái chứng nhận | Xuất báo cáo cho quản trị viên doanh nghiệp | Doanh nghiệp và LearnHub cần xác định căn cứ, phạm vi báo cáo và trách nhiệm đối với yêu cầu quyền. | Không xuất khóa học tự mua; hạn chế chi tiết theo nhu cầu; kiểm tra kênh tải tệp. |
| **LH-06** | Người yêu cầu hỗ trợ | Nội dung ticket, email, log liên quan | Điều tra và xử lý sự cố dịch vụ | Support Owner; Security tham gia khi liên quan an toàn; rà soát vai trò công cụ ticket. | Ticket có thể chứa dữ liệu của người thứ ba; giảm trường, che bớt và xóa theo lịch. |
| **LH-07** | Nhân viên LearnHub | Tài khoản công việc, log quản trị | Kiểm soát truy cập và phát hiện hành vi bất thường | Security/IT là đơn vị vận hành; HR/Privacy tham gia khi thay đổi mục đích dùng log. | Giới hạn người xem, tránh chuyển log sang đánh giá nhân sự không có cơ sở phù hợp. |
| **LH-08** | Ứng viên | CV, liên hệ, ghi chú phỏng vấn | Đánh giá tuyển dụng | HR Owner; đơn vị nền tảng tuyển dụng được phân vai theo thực tế. | Hạn chế hội đồng truy cập; có lịch xử lý hồ sơ không trúng tuyển; xem dữ liệu nhạy cảm tự phát sinh. |
| **LH-09** | Người liên hệ đối tác | Tên, email công việc, mã tài khoản portal | Phối hợp hợp đồng và cấp quyền tích hợp | Partnerships Owner; IT cấp/thu hồi quyền; xác định vai trò khi đối tác nhận dữ liệu khác. | Quyền theo dự án; lưu lịch liên hệ phù hợp; thu hồi tài khoản khi kết thúc. |
| **LH-10** | Người dùng nhận gợi ý | Lịch sử học, hồ sơ suy luận | Gợi ý khóa học dựa trên tiến độ | Product/Data Owner; Privacy xem xét mục đích mới và tác động của mô hình. | Giảm dữ liệu, giới hạn khả năng tái định danh, đánh giá rủi ro dự đoán sai và lưu đầu ra. |

### Hai điểm không được bỏ qua khi dùng bảng ví dụ

**Thứ nhất: vai trò có thể thay đổi theo hoạt động.** LearnHub có thể tự quyết định mục đích riêng đối với dữ liệu quản lý tài khoản hoặc dịch vụ B2C, nhưng xử lý tiến độ học theo chỉ dẫn của một doanh nghiệp ở một hoạt động B2B. Không thể gắn một vai trò cố định cho toàn bộ quan hệ rồi áp dụng máy móc cho mọi luồng dữ liệu.

**Thứ hai: danh mục dữ liệu cùng tên không bảo đảm cùng mục đích.** Email của học viên có thể được dùng để đăng nhập, gửi thông báo hoàn thành bài học, cấp hóa đơn và tiếp thị. Nếu thực tế có những mục đích hoặc bên nhận khác nhau, cần tách hoạt động đủ rõ trong ma trận.

## 6. Phân biệt trách nhiệm pháp lý, trách nhiệm nội bộ và quyền truy cập

Ba nhóm thuật ngữ này thường bị nhầm lẫn khi họp thiết kế:

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Bên kiểm soát dữ liệu (controller)** | Tổ chức nào quyết định mục đích và phương thức thiết yếu của hoạt động xử lý? | Tổ chức quyết định dùng tiến độ học để tạo bảng điểm theo chương trình. |
| **Bên xử lý dữ liệu (processor)** | Tổ chức nào xử lý thay mặt, theo chỉ dẫn được phép của bên kiểm soát? | Nhà cung cấp lưu trữ cơ sở dữ liệu theo chỉ dẫn và hợp đồng. |
| **Bên cùng kiểm soát / độc lập** | Có cùng quyết định mục đích và phương thức hay mỗi bên quyết định hoạt động riêng? | Hai tổ chức cùng thiết kế chương trình hoặc mỗi bên có một mục đích xử lý riêng. |
| **Data Owner nội bộ** | Ai sở hữu trách nhiệm quản trị tập dữ liệu hoặc mục đích nghiệp vụ? | Trưởng bộ phận Learning chịu trách nhiệm chất lượng và phạm vi báo cáo. |
| **System Owner / Data Custodian** | Ai vận hành hạ tầng, quyền truy cập, sao lưu, nhật ký, lưu giữ? | Đội Backend và SRE vận hành cơ sở dữ liệu, thực thi quy tắc xóa. |
| **DPO / đầu mối Privacy** | Ai tư vấn, giám sát, điều phối các công việc bảo vệ dữ liệu theo mô hình áp dụng? | Bộ phận Privacy rà soát đánh giá tác động, yêu cầu của cá nhân. |
| **RBAC / ABAC** | Ai **được phép** xem hoặc thao tác trên bản ghi cụ thể? | Quản trị viên tenant A chỉ xem học viên của A và những khóa được ủy quyền. |

Một nhân viên có quyền quản trị cơ sở dữ liệu có thể **thực hiện truy vấn** về mặt kỹ thuật, nhưng quyền đó không tự tạo **mục đích xử lý hợp lệ**. Ngược lại, một bên kiểm soát chịu trách nhiệm về quyết định xử lý vẫn cần giới hạn quyền truy cập thực tế.

### Dùng RACI cho một quy trình cụ thể

**RACI** là phương pháp phân công công việc:

- **R — Responsible:** người/nhóm trực tiếp làm việc.
- **A — Accountable:** người/nhóm chịu trách nhiệm cuối cùng về kết quả công việc trong cơ chế quản trị nội bộ; nên có đầu mối chính rõ ràng.
- **C — Consulted:** bên được tham vấn trước quyết định.
- **I — Informed:** bên được cập nhật kết quả.

Ví dụ **ma trận RACI nội bộ LearnHub** cho hoạt động quản lý vòng đời dữ liệu:

| Công việc | Product Owner | Backend/SRE | Privacy/Legal | Security | Support |
|---|:---:|:---:|:---:|:---:|:---:|
| Xác định mục đích và trường dữ liệu tối thiểu | **A/R** | C | C | C | I |
| Hiện thực phân quyền API và tách tenant | A | **R** | C | C | I |
| Rà soát chính sách quyền riêng tư/căn cứ xử lý | C | I | **A/R** | C | C |
| Triển khai quy tắc lưu giữ và xóa trong hệ thống | A | **R** | C | C | I |
| Xác định biện pháp kỹ thuật cho dữ liệu nhạy cảm | C | R | C | **A** | I |
| Tiếp nhận yêu cầu quyền của cá nhân | I | C | **A** | C | **R** |

**Cách đọc:** Product Owner là đầu mối chịu trách nhiệm kết quả về mục đích và dữ liệu tối thiểu; Backend/SRE triển khai kỹ thuật; Privacy/Legal tư vấn và phụ trách nội dung pháp lý. Bảng chỉ minh họa cơ cấu nội bộ. Một tổ chức khác có thể phân công khác; không suy ra từ RACI rằng Product Owner cá nhân là “bên kiểm soát dữ liệu” theo pháp luật.

Đối với yêu cầu liên quan nhiều pháp nhân, phải ghi rõ đầu mối và quy trình **phối hợp liên tổ chức** trong hợp đồng, DPA hoặc thỏa thuận áp dụng. RACI nội bộ không thể thay thế việc xác định trách nhiệm giữa khách hàng doanh nghiệp, nhà vận hành và nhà cung cấp.

## 7. Ma trận theo vòng đời dữ liệu

Một ma trận hữu ích cần theo dõi trách nhiệm **trước, trong và sau** xử lý:

~~~mermaid
flowchart TD
    A["Xác định chủ thể và mục đích"] --> B["Phân loại dữ liệu và đánh giá cần thiết"]
    B --> C["Căn cứ, thông báo, lựa chọn"]
    C --> D["Thu thập, tạo hoặc nhận dữ liệu"]
    D --> E["Lưu trữ, sử dụng và phân quyền"]
    E --> F{"Chia sẻ / phân tích / mục đích mới?"}
    F -->|"Có"| G["Rà soát vai trò, bên nhận, rủi ro và cập nhật ma trận"]
    G --> E
    F -->|"Không"| H["Rà soát thời hạn và yêu cầu của chủ thể"]
    H --> I["Xóa, hủy, ẩn danh hoặc tiếp tục giữ khi có cơ sở phù hợp"]
~~~

| Giai đoạn | Quyết định trong ma trận | Chủ thể / đầu mối cần tham gia |
|---|---|---|
| **Định hình tính năng** | Tại sao cần dữ liệu, có giải pháp ít xâm phạm hơn không? | Product Owner, Privacy, người phụ trách nghiệp vụ. |
| **Thu thập** | Cần những trường nào, thông báo khi nào, nguồn dữ liệu từ đâu? | Product, UX, Backend, Privacy. |
| **Xử lý** | Ai truy cập, tách tenant ra sao, dữ liệu có bị suy luận và dùng cho quyết định không? | Backend, Security, Data, nghiệp vụ. |
| **Chia sẻ** | Nhận dữ liệu là ai, vai trò gì, dữ liệu nào, chuyển đi đâu, vì mục đích gì? | Partnerships/Vendor Management, Security, Privacy, Product. |
| **Lưu giữ** | Mốc bắt đầu và kết thúc là gì; dữ liệu có nghĩa vụ lưu độc lập không? | Data Owner, Legal/Privacy, Backend/SRE. |
| **Xóa hoặc ẩn danh** | Dữ liệu nào được xóa, ai thực thi và xác minh, bản sao lưu xử lý thế nào? | Backend/SRE, Data Owner, đầu mối Privacy. |
| **Yêu cầu và sự cố** | Ai tiếp nhận, xác minh, quyết định, thực hiện và phản hồi? | Support, Privacy, Security, Data Owner, các bên liên quan. |

Không nên để **cột “lưu giữ” trống** chỉ vì tính năng chưa triển khai xong. Đây là một yêu cầu cần thiết kế: khi không có chính sách đã chốt, ghi “cần xác định” và đặt người chịu trách nhiệm cùng điều kiện trước khi đưa tính năng vào hoạt động.

## 8. Từ ma trận đến giới hạn quyền và chia sẻ dữ liệu

Giả sử tổ chức khách hàng A đặt hàng đào tạo cho nhân viên Lan. Lan có thêm một tài khoản mua khóa học cá nhân. Cùng một người nhưng xuất hiện ở hai **ngữ cảnh xử lý**:

~~~text
Lan
├─ Ngữ cảnh 1: Người học thuộc doanh nghiệp A
│  ├─ Dữ liệu: khóa được giao, tiến độ chương trình A
│  ├─ Người nhận: quản trị viên A trong phạm vi đã xác định
│  └─ Quy tắc: chỉ báo cáo dữ liệu thuộc chương trình A
└─ Ngữ cảnh 2: Khách hàng cá nhân
   ├─ Dữ liệu: khóa tự mua, hóa đơn riêng, yêu cầu hỗ trợ
   ├─ Người nhận: chính Lan và bộ phận có nhiệm vụ phù hợp
   └─ Quy tắc: không tự đưa vào báo cáo đào tạo của A
~~~

Mã định danh tài khoản có thể liên kết hai hồ sơ, nhưng không thể từ đó suy ra quyền chia sẻ toàn bộ thông tin qua hai ngữ cảnh. Ma trận nên ghi rõ **phạm vi tenant**, **phạm vi khóa học**, **mục đích**, **trường dữ liệu có thể xuất**, **kênh xuất**, **vai trò bên nhận** và **hạn chế truy cập sau xuất**.

### Checklist khi thêm một bên nhận

1. **Tư cách bên nhận:** người trong cùng tổ chức, đơn vị khác, nhà cung cấp dịch vụ, bên xử lý hay bên quyết định mục đích độc lập?
2. **Mục đích:** bên nhận dùng dữ liệu để làm gì, có trùng mục đích đã xác định hay là mục đích mới?
3. **Phạm vi:** trường nào thực sự cần, số bản ghi và mức định danh có thể giảm không?
4. **Căn cứ và minh bạch:** điều kiện chia sẻ, thông báo, lựa chọn của cá nhân đã được xem xét chưa?
5. **Bảo vệ và hợp đồng:** có giới hạn chỉ dẫn, nhân sự truy cập, nhà thầu phụ, chuyển dữ liệu xuyên biên giới, biện pháp bảo mật và điều kiện xử lý khi chấm dứt không?
6. **Vòng đời:** bên nhận giữ bao lâu, xóa hoặc trả dữ liệu bằng cách nào, xử lý yêu cầu quyền và sự cố qua đầu mối nào?

**Ví dụ không nên làm:** tải toàn bộ file Excel gồm tên, email, điểm, log để gửi cho đối tác phân tích “xem có insight gì” mà chưa xác định mục đích, phạm vi dữ liệu và trách nhiệm. Có thể bắt đầu bằng báo cáo tổng hợp phù hợp, trường dữ liệu đã giảm hoặc môi trường đánh giá có kiểm soát sau khi xác định cơ sở xử lý.

## 9. Từ ma trận đến xử lý quyền của chủ thể dữ liệu

Quyền của cá nhân có thể bao gồm được thông tin, truy cập, chỉnh sửa, xóa, rút đồng ý, phản đối hoặc hạn chế xử lý và di chuyển dữ liệu theo quy định áp dụng. Quyền, điều kiện, ngoại lệ, trách nhiệm và thời hạn phản hồi phải được xác định theo pháp luật và quan hệ thực tế.

Một yêu cầu “cho tôi xem dữ liệu của mình” cần truy qua **các dòng ma trận liên quan đến người đó**: tài khoản học, giao dịch cá nhân, ticket, kết quả đào tạo do doanh nghiệp giao, log kỹ thuật, dữ liệu suy luận, dữ liệu tại đối tác và kho phân tích khi phù hợp.

### Phối hợp ở cấp hoạt động

~~~mermaid
flowchart LR
    A["Cá nhân gửi yêu cầu"] --> B["Tiếp nhận và xác minh phù hợp"]
    B --> C["Tra ma trận: chủ thể + ngữ cảnh + hệ thống"]
    C --> D["Xác định bên kiểm soát / bên xử lý theo hoạt động"]
    D --> E["Đánh giá quyền, ngoại lệ, nghĩa vụ lưu"]
    E --> F["Các Owner thực thi ở hệ thống và bên nhận"]
    F --> G["Xác nhận, phản hồi, lưu dấu xử lý phù hợp"]
~~~

| Tình huống | Dùng ma trận để xác định | Lỗi cần tránh |
|---|---|---|
| Người dùng yêu cầu **truy cập** | Hệ thống nào chứa dữ liệu cá nhân của họ, trường nào có thể cung cấp, bên nào phản hồi. | Chỉ lấy bảng \`users\`, bỏ sót lịch sử học và hồ sơ suy luận. |
| Khách hàng muốn **sửa thông tin** | Nguồn gốc dữ liệu nào là chuẩn, dữ liệu đã đồng bộ sang các hệ thống nào. | Sửa một hệ thống nhưng để bản sao sai tiếp tục được dùng. |
| Cá nhân yêu cầu **xóa** | Hoạt động nào được xóa, bản ghi nào phải giữ hợp lệ, ai xóa bản sao và nhà cung cấp. | Hứa xóa mọi thứ ngay lập tức mà chưa xét nghĩa vụ lưu hoặc vai trò các bên. |
| Nhân viên **nghỉ việc** | Khác biệt giữa thu hồi tài khoản, kết thúc quyền truy cập và thời hạn lưu hồ sơ. | Xóa nhầm bằng chứng cần giữ hoặc giữ tài khoản truy cập đang hoạt động. |
| Người dùng **rút đồng ý tiếp thị** | Dòng hoạt động tiếp thị, nơi lưu lựa chọn và bên cung cấp dịch vụ gửi thư. | Xóa tài khoản dịch vụ chính hoặc tiếp tục gửi bản tin do chưa đồng bộ lựa chọn. |

**Quy tắc:** cùng một người có thể có nhiều ngữ cảnh và nhiều căn cứ lưu. Ma trận giúp nhận diện nhưng không tự quyết định yêu cầu hợp lệ hay không; việc xác minh, đánh giá ngoại lệ và phản hồi cần do bên có thẩm quyền thực hiện.

## 10. Ma trận dùng cho quản lý lưu giữ và xóa

Để một dòng ma trận có thể dẫn đến thao tác thực tế, đừng chỉ ghi “retention = 12 months” khi chưa xác định điều kiện áp dụng. Cần làm rõ:

- **Phân loại bản ghi:** log đăng nhập, tiến độ học, hóa đơn, ticket và hồ sơ nhân sự có quy tắc khác nhau.
- **Mốc bắt đầu:** thời điểm tạo bản ghi, chấm dứt hợp đồng, tài khoản ngừng hoạt động, hoàn tất yêu cầu hay một mốc khác.
- **Mục đích và cơ sở lưu:** lưu để cung cấp dịch vụ, đáp ứng nghĩa vụ pháp lý, giải quyết tranh chấp hoặc lý do hợp lệ khác.
- **Thời hạn hoặc tiêu chí:** con số và điều kiện rõ ràng theo chính sách đã được chốt; có cách xử lý trường hợp đặc biệt.
- **Vị trí và bản sao:** cơ sở dữ liệu chính, cache, file xuất, BI, công cụ hỗ trợ, đối tác, bản sao lưu.
- **Thực thi và xác nhận:** ai chạy quy trình, ai theo dõi lỗi và ai xác minh kết quả.

Ví dụ minh họa một dòng lưu giữ:

~~~yaml
activity_id: LH-06
subject_group: support_requesters
data_category: support_ticket
purpose: resolve_support_issue
source_system: ticket_portal
locations:
  - ticket_service
  - operational_backup
retention:
  rule_reference: TICKET_RETENTION_POLICY
  start_event: ticket_closure
  duration: determine_from_approved_policy
  deletion_owner: support_platform_team
  backup_handling: follow_documented_backup_expiry
rights_workflow: privacy_request_process
review_status: pending_approved_duration
~~~

Đây là **minh họa cấu trúc quản trị**, không phải chính sách đã được phê duyệt. Đặc biệt, bản sao lưu có thể theo chu kỳ hết hạn riêng; cần có cách ngăn phục hồi sai mục đích và xử lý dữ liệu khi khôi phục theo quy định, chính sách áp dụng.

## 11. Xây ma trận trong sáu bước

### Bước 1 — Chọn ranh giới và lập danh sách hoạt động

Chọn một hệ thống, sản phẩm hoặc quy trình đủ rõ, ví dụ “đăng ký, học và xuất báo cáo cho khách hàng B2B”. Xác định hoạt động cụ thể: tạo tài khoản, ghi tiến độ, gửi nhắc học, xuất báo cáo, phân tích và xóa sau khi hết thời hạn.

### Bước 2 — Liệt kê nhóm chủ thể và nguồn dữ liệu

Với mỗi hoạt động, hỏi dữ liệu nói về ai: học viên, quản trị viên doanh nghiệp, người mua, nhân viên hỗ trợ, người thuộc đối tác hay người thứ ba. Rà soát dữ liệu nhập trực tiếp, log, tệp tải lên, dữ liệu do tổ chức khác cung cấp và kết quả suy luận.

### Bước 3 — Vẽ luồng và mục đích theo từng hoạt động

Xác định dữ liệu đi từ đâu tới đâu, nơi lưu, công cụ phân tích, nhà cung cấp và API xuất dữ liệu. Ghi mục đích cho từng lần sử dụng đáng kể; nếu dữ liệu được dùng cho mục đích mới, thêm dòng hoặc đánh giá cập nhật dòng hiện tại.

### Bước 4 — Xác định vai trò và phân công

Đánh giá tổ chức nào quyết định mục đích, phương thức thiết yếu; tổ chức nào xử lý theo chỉ dẫn, bên nào nhận dữ liệu. Gán Owner nghiệp vụ, nhóm kỹ thuật, Security, Privacy và đơn vị vận hành đối tác. Làm rõ RACI hoặc đầu mối tương đương đối với công việc có nhiều nhóm phối hợp.

### Bước 5 — Gắn yêu cầu bảo vệ và thực thi

Điền căn cứ xử lý theo đánh giá có thẩm quyền, thông báo và lựa chọn, giới hạn trường, quyền truy cập theo ngữ cảnh, thời hạn lưu và xóa, điều kiện chia sẻ/chuyển dữ liệu, kênh xử lý quyền và rủi ro cần PIA/DPIA.

### Bước 6 — Xác nhận, áp dụng và cập nhật

Đề nghị từng Owner xác nhận dòng thuộc phạm vi mình, ghi phiên bản và ngày rà soát. Đưa ma trận vào quy trình thiết kế tính năng, thay đổi schema, ký hợp đồng nhà cung cấp, kiểm tra quyền truy cập và lập kế hoạch xóa. Rà soát lại khi đổi mục đích, thêm đối tác, phát sinh loại dữ liệu mới hoặc thay đổi luật áp dụng.

~~~mermaid
flowchart LR
    A["1. Phạm vi và hoạt động"] --> B["2. Chủ thể và nguồn"]
    B --> C["3. Luồng và mục đích"]
    C --> D["4. Vai trò và Owner"]
    D --> E["5. Kiểm soát vòng đời"]
    E --> F["6. Xác nhận và rà soát"]
    F -->|"Thay đổi hệ thống / mục đích"| C
~~~

## 12. Kiểm tra độ đầy đủ và chất lượng của ma trận

Một ma trận dài chưa chắc hữu ích. Nên đánh giá liệu ma trận có trả lời được các câu hỏi **ra quyết định** hay không.

| Phép kiểm | Dấu hiệu đạt | Dấu hiệu cần sửa |
|---|---|---|
| **Bao phủ chủ thể** | Có người dùng chưa đăng ký, người dùng B2B, khách hàng, nhân viên, đối tác và người thứ ba khi liên quan. | Chỉ có nhãn “users” cho mọi bản ghi. |
| **Mục đích rõ ràng** | Dòng mô tả mục đích đủ cụ thể để kiểm tra sự cần thiết. | “Analytics”, “business”, “for future use” không giải thích việc xử lý. |
| **Vai trò có căn cứ** | Mỗi hoạt động xác định bên quyết định và xử lý theo thực tế, có đầu mối rà soát. | Gắn mọi nhà cung cấp là processor chỉ vì hợp đồng gọi là vendor. |
| **Ranh giới truy cập** | Có phạm vi tenant, trường dữ liệu và nhóm được phép xem. | “Admin: full access” cho mọi mục đích. |
| **Dữ liệu tối thiểu** | Giải thích vì sao cần từng loại dữ liệu, có xem phương án ít xâm phạm. | Thu toàn bộ hồ sơ để tiện dùng về sau. |
| **Chia sẻ** | Ghi bên nhận, mục đích, luồng và biện pháp phù hợp. | Chỉ ghi tên API mà không rõ bên nào nhận dữ liệu. |
| **Lưu giữ và xóa** | Có quy tắc, mốc, Owner và cách xử lý bản sao. | “Keep forever”, “delete as needed”. |
| **Yêu cầu của chủ thể** | Có cách tìm dữ liệu trên các hệ thống và đầu mối điều phối. | Chỉ biết xóa bảng tài khoản chính. |
| **Tính cập nhật** | Có Owner, ngày rà soát, tham chiếu chính sách và điều kiện cập nhật. | Bảng không được xem lại sau khi thêm nhà cung cấp AI. |

### Cảnh báo khi phát hiện ô trống

Một ô trống ở cột **“căn cứ xử lý”**, **“bên nhận”** hoặc **“lưu giữ”** không nên được hiểu là “không áp dụng”. Hãy dùng trạng thái có chủ đích, ví dụ **chưa xác minh**, **không áp dụng kèm lý do**, **đang chờ đánh giá** hoặc **đã phê duyệt**, cùng đầu mối và điều kiện hoàn tất. Cách này giúp tránh việc người đọc hiểu sự im lặng là một quyết định.

## 13. Khi thay đổi sản phẩm: dùng ma trận để đánh giá tác động

Giả sử LearnHub muốn dùng mô hình AI để **dự đoán học viên có nguy cơ bỏ khóa** và gửi danh sách cho quản lý đào tạo của khách hàng doanh nghiệp.

Nhóm phát triển đề xuất lấy tiến độ học, địa chỉ IP, thời gian trực tuyến, nội dung ticket và lịch sử mua khóa cá nhân. Ma trận hiện tại chỉ cho phép ghi tiến độ để phục vụ khóa đã phân công.

Các câu hỏi phải kiểm tra trước khi mở rộng:

1. **Chủ thể nào bị tác động?** Học viên thuộc khách hàng doanh nghiệp, có thể bao gồm cả người đồng thời mua khóa học riêng.
2. **Dữ liệu nào thật sự cần thiết?** Bắt đầu với dữ liệu tiến độ liên quan; loại bỏ log chi tiết, ticket hoặc lịch sử mua cá nhân nếu chưa chứng minh được sự cần thiết và điều kiện xử lý.
3. **Mục đích mới là gì?** Từ ghi nhận hoàn thành sang dự đoán hành vi và chia sẻ nhãn rủi ro. Cần đánh giá lại căn cứ và tính tương thích theo luật áp dụng.
4. **Ai quyết định mô hình và bên nhận?** Khách hàng doanh nghiệp có quyết định mục đích dự đoán không, LearnHub có tự quyết định việc tái sử dụng dữ liệu không, nhà cung cấp AI có dùng dữ liệu cho mục đích riêng không?
5. **Người học được thông tin ra sao?** Nêu rõ dữ liệu được phân tích, kết quả dự đoán, bên nhận và quyền/lựa chọn tương ứng.
6. **Rủi ro đối với cá nhân là gì?** Dự đoán sai, phân loại bất lợi, giám sát quá mức, lộ đặc điểm riêng tư hoặc ghép hồ sơ ngoài ngữ cảnh.
7. **Kiểm soát nào giảm rủi ro?** Giảm trường, kiểm tra chất lượng mô hình, giới hạn người nhận, không dùng điểm rủi ro làm quyết định tự động có tác động lớn khi chưa đánh giá điều kiện liên quan, thời hạn lưu phù hợp.

Một **PIA** có thể giúp phân tích mục đích, tác động và lựa chọn thiết kế; **DPIA** có thể bắt buộc trong các trường hợp rủi ro cao theo quy định áp dụng. Ma trận cho thấy chính xác **dòng hoạt động nào đổi**, giúp việc đánh giá tác động tập trung và có thể theo dõi kết quả.

### Bảng thay đổi mẫu

| Nội dung | Trước khi thêm AI | Đề xuất sau thay đổi | Quyết định cần hoàn tất |
|---|---|---|---|
| **Mục đích** | Lưu tiến độ khóa học được phân công. | Suy luận nguy cơ bỏ khóa. | Đánh giá mục đích mới và căn cứ liên quan. |
| **Dữ liệu** | ID, khóa, trạng thái hoàn thành. | Thêm IP, ticket, lịch sử mua cá nhân. | Loại hoặc giới hạn trường không cần thiết, kiểm tra độ nhạy cảm và nguồn. |
| **Đầu ra** | Báo cáo hoàn thành. | Điểm rủi ro theo cá nhân. | Xem đây là dữ liệu cá nhân suy luận và rủi ro quyết định sai. |
| **Bên nhận** | Quản trị viên có quyền với chương trình. | Quản lý đào tạo và nhà cung cấp AI. | Xác định vai trò, phạm vi, hợp đồng, khả năng dùng dữ liệu riêng. |
| **Lưu giữ** | Theo lịch của tiến độ học. | Bản sao dữ liệu huấn luyện và dự đoán. | Bổ sung quy tắc và cơ chế xóa/đáp ứng quyền. |

## 14. Bài tập thực hành có lời giải

**Bối cảnh:** một doanh nghiệp mua 100 tài khoản học từ LearnHub. Nhân viên Bình được cấp tài khoản. Bình gửi ticket hỗ trợ có ảnh chụp màn hình chứa tên một đồng nghiệp. LearnHub thuê nhà cung cấp \`MailService\` gửi email nhắc học và dự định bán báo cáo phân tích hành vi tổng hợp cho một đơn vị tư vấn.

**Yêu cầu:** Lập các dòng ma trận ban đầu và xác định điểm phải kiểm tra thêm.

| Dòng | Chủ thể | Dữ liệu | Hoạt động | Trách nhiệm / điểm cần xác minh |
|---|---|---|---|---|
| **T-01** | Bình, học viên doanh nghiệp | Email công việc, mã tài khoản | Cấp và xác thực tài khoản | Xác định vai trò LearnHub/doanh nghiệp; Product và Identity chịu trách nhiệm vận hành; giới hạn tenant. |
| **T-02** | Bình | Lịch sử hoàn thành và thời điểm học | Ghi tiến độ khóa được giao | Chốt phạm vi báo cáo cho doanh nghiệp, căn cứ và thời hạn; Learning Owner/Backend thực hiện. |
| **T-03** | Bình **và đồng nghiệp xuất hiện trong ảnh** | Ticket, ảnh, tên người thứ ba | Hỗ trợ khắc phục lỗi | Support giới hạn truy cập và che dữ liệu thừa; kiểm tra lưu giữ và kênh tải tệp. |
| **T-04** | Bình | Email, trạng thái nhắc học | Gửi thông báo dịch vụ qua MailService | Xác định mục đích, vai trò của MailService, trường được truyền, trách nhiệm xóa/dừng gửi. |
| **T-05** | Nhóm học viên; có thể suy ra cá nhân trong nhóm nhỏ | Thống kê lượt học, tỷ lệ hoàn thành | Chia sẻ báo cáo với đơn vị tư vấn | Kiểm tra khả năng tái nhận diện, mục đích mới, bên nhận và các điều kiện chia sẻ trước khi xuất. |

**Giải thích:**

- Ảnh Bình gửi có dữ liệu của **người thứ ba**; không thể chỉ kiểm kê Bình vì Bình là người mở ticket.
- Nếu \`MailService\` xử lý email theo chỉ dẫn của LearnHub, vai trò xử lý cần thể hiện trong hợp đồng và ma trận; nếu nhà cung cấp tự dùng dữ liệu cho mục đích khác, cần đánh giá riêng hoạt động đó.
- Báo cáo “tổng hợp” không mặc nhiên ẩn danh. Một nhóm chỉ có một học viên hoặc bộ lọc quá chi tiết có thể làm lộ thông tin cá nhân.
- Khi Bình rời doanh nghiệp, cần xem yêu cầu thu hồi quyền tài khoản, lịch lưu giữ và phạm vi xóa/giữ của từng hoạt động. Không nên xóa ticket hoặc dữ liệu giao dịch theo một quy tắc chung mà chưa đánh giá nhu cầu và nghĩa vụ hợp lệ.

### Câu hỏi tự kiểm

**1.** Tại sao không nên dùng duy nhất một dòng “email của mọi người” trong ma trận?  
**Gợi ý đáp án:** Email phục vụ nhiều mục đích (đăng nhập, hóa đơn, thông báo, tiếp thị) và nhiều nhóm chủ thể; căn cứ xử lý, bên nhận, thời hạn và quyền có thể khác nhau.

**2.** Một bộ phận được giao chữ **A** trong RACI có tự trở thành bên kiểm soát dữ liệu không?  
**Gợi ý đáp án:** Không. **A** là trách nhiệm quản trị công việc nội bộ; controller được xác định theo thực tế quyết định mục đích và phương thức thiết yếu trong pháp luật áp dụng.

**3.** Nếu báo cáo đã bỏ tên và email, có được gửi cho bất kỳ đối tác nào không?  
**Gợi ý đáp án:** Không thể kết luận như vậy. Cần đánh giá khả năng liên kết, tái nhận diện, mục đích, căn cứ chia sẻ, vai trò bên nhận và biện pháp bảo vệ.

**4.** Vì sao cùng một người xuất hiện ở các dòng “học viên B2B” và “khách hàng B2C”?  
**Gợi ý đáp án:** Một cá nhân có thể có nhiều mối quan hệ và ngữ cảnh; dữ liệu, quyền truy cập, bên quyết định và thời hạn lưu không nhất thiết giống nhau.

## 15. Checklist bàn giao một ma trận đủ dùng

Trước khi coi ma trận đã sẵn sàng cho triển khai, hãy đối chiếu:

- [ ] Có đủ **nhóm chủ thể** và các ngữ cảnh quan hệ; không bỏ sót người chưa có tài khoản hoặc người thứ ba xuất hiện trong dữ liệu?
- [ ] Mỗi dòng có **mục đích và hoạt động** cụ thể; dùng lại dữ liệu cho mục đích khác đã được nhận diện và đánh giá?
- [ ] Các trường dữ liệu và nguồn được ghi đủ để kiểm tra **giảm thiểu thu thập** và khả năng nhận diện?
- [ ] Đã xác định **bên quyết định mục đích, bên xử lý, bên nhận** và phân công **Owner/RACI nội bộ**, không nhầm hai lớp trách nhiệm?
- [ ] Có quy tắc **truy cập theo vai trò và ngữ cảnh**, đặc biệt với tenant, dữ liệu nhân viên và nhà cung cấp?
- [ ] Đã xem **căn cứ, thông báo, đồng ý/lựa chọn khi cần**, chính sách chia sẻ và chuyển dữ liệu theo phạm vi áp dụng?
- [ ] Có **thời hạn hoặc tiêu chí lưu**, đầu mối thực thi xóa và phương án xử lý dữ liệu đã được sao chép?
- [ ] Có thể xác định Owner và hệ thống cần phối hợp khi phát sinh **yêu cầu của chủ thể dữ liệu**?
- [ ] Đã đánh giá rủi ro của **giám sát, hồ sơ hóa, dữ liệu có thể nhạy cảm, phân loại tự động** và nhu cầu PIA/DPIA?
- [ ] Có ngày rà soát, phiên bản, liên kết đến hồ sơ nguồn và cơ chế cập nhật khi thay đổi tính năng hoặc nhà cung cấp?

**Ghi nhớ:** Ma trận chủ thể, dữ liệu và trách nhiệm chỉ phát huy tác dụng khi mỗi dòng trả lời được **dữ liệu về ai, loại nào, xử lý để làm gì, ai được quyết định và thực hiện, ai có quyền truy cập, chia sẻ cho ai, lưu bao lâu và giải quyết quyền của cá nhân thế nào**. Đây là cầu nối giữa thiết kế sản phẩm, quản trị dữ liệu, trách nhiệm của các bên và thực thi Privacy by Design suốt vòng đời dữ liệu cá nhân.
