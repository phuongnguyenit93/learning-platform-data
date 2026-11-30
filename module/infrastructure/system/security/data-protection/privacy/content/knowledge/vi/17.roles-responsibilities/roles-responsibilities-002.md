# Trách nhiệm của product manager

**Chương:** Vai trò và trách nhiệm  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích và giảm thu thập đến thông báo minh bạch, quyền của chủ thể dữ liệu, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

Giả sử Product Manager (PM) của LearnHub đề xuất tính năng “nhắc học viên có nguy cơ bỏ khóa”. Để nhanh ra mắt, nhóm sản phẩm muốn thu mọi sự kiện click, lịch sử hỗ trợ, điểm kiểm tra và lịch đăng nhập; nhóm Data muốn giữ dữ liệu lâu dài để huấn luyện mô hình; một khách hàng doanh nghiệp đề nghị nhận cả điểm dự đoán của nhân viên. Kỹ thuật có thể triển khai được, nhưng **ai đặt câu hỏi về mục đích, mức dữ liệu cần thiết, người nhận và tác động đối với học viên trước khi viết code?**

**Product Manager có vai trò chủ chốt trong Privacy by Design**: chuyển nhu cầu kinh doanh thành một sản phẩm có **mục đích xử lý rõ, phạm vi dữ liệu tương xứng, mặc định phù hợp, trải nghiệm minh bạch, ranh giới chia sẻ, đường thực hiện quyền và các điều kiện kiểm chứng trước phát hành**. PM không làm thay Privacy, Legal, Security, Engineering hoặc Data Owner; PM phải **đưa các yêu cầu ấy vào sản phẩm, làm rõ quyết định còn thiếu, phân công và theo dõi đến kết quả**.

> **Giới hạn pháp lý:** Trách nhiệm của một PM trong nội bộ khác với tư cách **controller/processor** của một tổ chức theo pháp luật áp dụng. Chức danh PM không tự khiến cá nhân ấy trở thành “bên kiểm soát dữ liệu”, DPO hay người được phép phê duyệt căn cứ pháp lý. Nghĩa vụ thông báo, đồng ý, chuyển dữ liệu, lưu giữ, quyền chủ thể và PIA/DPIA tùy chế độ luật, hoạt động, hợp đồng và các vai trò thực tế. Bài dùng ví dụ học tập và quy trình phối hợp; không thay thế đánh giá pháp lý hoặc quy định quản trị của tổ chức.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao PM phải chịu trách nhiệm **đưa quyền riêng tư thành yêu cầu sản phẩm có thể thực thi và kiểm tra**, thay vì chỉ “chuyển ticket sang Legal”.
2. Phân biệt việc PM **đề xuất, điều phối, quyết định về sản phẩm** với thẩm quyền của **Privacy/Legal, Data Owner, Security, Engineering, DPO và tổ chức controller/processor**.
3. Xác định câu hỏi riêng tư cho các giai đoạn **discovery, PRD, thiết kế UX, kiến trúc, phát hành, vận hành và kết thúc tính năng**.
4. Viết mục đích xử lý, giới hạn dữ liệu, điều kiện chia sẻ, yêu cầu lưu/xóa và **acceptance criteria** phù hợp cho một user story.
5. Thực hành nhận diện khi nào phải **chuyển cấp đánh giá rủi ro hoặc PIA/DPIA**, nhất là với dữ liệu nhạy cảm, AI và báo cáo B2B.
6. Dùng ma trận trách nhiệm, checklist phát hành, chỉ số sản phẩm và hồ sơ quyết định để vận hành **Privacy by Design** một cách nhất quán.

## 2. Product Manager chịu trách nhiệm điều gì?

PM giữ vai trò kết nối **giá trị sản phẩm, khả năng triển khai và tác động tới cá nhân**. Nếu Product chỉ tối ưu “số người đăng ký”, “tỷ lệ hoàn thành khóa” hoặc “doanh thu”, rất dễ bỏ qua dữ liệu quá mức, mục đích mới, ranh giới doanh nghiệp và chi phí thực hiện quyền về sau.

Có thể mô tả trách nhiệm thực hành của PM bằng sáu động từ:

| Động từ | Công việc của PM | Đầu ra phải nhìn thấy |
|---|---|---|
| **Làm rõ** | Nhu cầu người dùng, mục đích, đối tượng chịu tác động và giá trị chức năng. | Problem statement, purpose statement, nhóm chủ thể. |
| **Giới hạn** | Dữ liệu, tính năng, người nhận, mặc định và cách dùng ngoài phạm vi. | In-scope/out-of-scope, data requirements, quyết định không thu. |
| **Kết nối** | Product với Privacy, Legal, Engineering, Security, Data, Support và nhà cung cấp. | Owner, đầu mối review, điểm chuyển giao, decision log. |
| **Ưu tiên** | Đưa kiểm soát riêng tư vào backlog và các mốc phát hành. | Acceptance criteria, release gates, hạng mục giảm rủi ro. |
| **Kiểm chứng** | Đòi bằng chứng hệ thống vận hành đúng yêu cầu, không chỉ có checkbox phê duyệt. | Test cases, kết quả review, đối soát UX/API/SDK/retention. |
| **Duy trì** | Rà soát khi thêm trường dữ liệu, đổi mục đích, model, nhà cung cấp hoặc vòng đời dữ liệu. | Change review, cập nhật notice, backlog vận hành, decommission plan. |

**PM không nhất thiết tự viết kiểm soát mã hóa, vận hành kho dữ liệu hoặc quyết định nghĩa vụ pháp luật.** Nhưng nếu tính năng chưa xác định rõ loại dữ liệu nào được chuyển cho doanh nghiệp, PM không nên tuyên bố “đã sẵn sàng” chỉ vì API đã chạy.

### Một câu hỏi định hướng

> “Chúng ta có thể mô tả rõ **vì sao** cần xử lý dữ liệu này, **cần chính xác dữ liệu nào**, **ai được dùng**, **đến khi nào**, **người dùng biết/lựa chọn/thực hiện quyền ra sao**, và **bằng chứng nào chứng minh sản phẩm làm đúng** không?”

Nếu một vế chưa có lời giải có trách nhiệm, đó là khoảng trống sản phẩm hoặc quản trị cần xử lý.

## 3. Phân biệt trách nhiệm PM với các vai trò pháp lý và kỹ thuật

**Controller/processor** được xác định từ hoạt động và luật áp dụng, không từ tên phòng ban. **DPO** hoặc đầu mối Privacy có trách nhiệm chuyên môn/độc lập riêng khi được bổ nhiệm theo yêu cầu; PM không nên tự coi review của mình là ý kiến pháp lý.

| Vai trò | Trách nhiệm điển hình | PM cần phối hợp như thế nào? |
|---|---|---|
| **Product Manager / Product Owner** | Quyết định mục tiêu và phạm vi tính năng trong thẩm quyền; quản lý ưu tiên, rủi ro sản phẩm và acceptance criteria. | Chủ động đưa yêu cầu riêng tư vào PRD, thiết kế, release gate và vận hành. |
| **Privacy / Data Protection team** | Tư vấn nguyên tắc xử lý, đánh giá rủi ro, minh bạch, quyền cá nhân và biện pháp tổ chức. | Cung cấp facts về hoạt động; thực hiện review, tiếp nhận yêu cầu cải tiến. |
| **Legal** | Phân tích căn cứ pháp luật, quyền/nghĩa vụ, điều khoản, chuyển dữ liệu và ngoại lệ. | Không tự kết luận “hợp pháp” từ sự đồng ý hoặc điều khoản do Product tự viết. |
| **DPO khi được chỉ định** | Vai trò giám sát/tư vấn độc lập theo khung pháp luật và cơ cấu tương ứng. | Tham vấn đúng điểm, tôn trọng chức năng và đường chuyển cấp. |
| **Data Owner / Business Owner** | Chịu trách nhiệm được tổ chức phân công đối với tập dữ liệu/quy tắc xử lý, chất lượng và vòng đời. | Xác định Owner từng dữ liệu, đặc biệt khi dùng lại dữ liệu từ sản phẩm khác. |
| **Engineering / Architecture** | Thiết kế và triển khai schema, API, phân quyền, event, retention, xử lý lỗi. | Giao tiêu chí có thể kiểm thử; không giao yêu cầu mơ hồ “đảm bảo privacy”. |
| **Security / SRE** | Bảo vệ an toàn, quản lý truy cập, log, giám sát, ứng phó sự cố, khôi phục. | Phân biệt kiểm soát an toàn với mục đích/tính cần thiết của dữ liệu. |
| **Data / AI** | Phân tích dữ liệu, tạo suy luận, kiểm tra chất lượng và giới hạn mô hình. | Yêu cầu nêu nguồn dữ liệu, mục đích, nhóm người chịu tác động, đầu ra và người nhận. |
| **UX / Content Design** | Thông tin dễ hiểu, lựa chọn có ý nghĩa, khả năng tiếp cận và hành trình quyền. | Đưa thông báo/consent/DSAR vào thiết kế đúng ngữ cảnh. |
| **Support / Privacy Operations** | Tiếp nhận, định tuyến và xử lý phản hồi/yêu cầu cá nhân. | Bảo đảm tính năng có đường sửa sai và không tạo nghĩa vụ không thể thực thi. |
| **Procurement / Vendor Management** | Thẩm định nhà cung cấp, điều kiện hợp đồng, nhà thầu phụ, xóa dữ liệu. | Đề xuất phạm vi dữ liệu cần chuyển; không tích hợp SDK trước khi đánh giá. |

### Trách nhiệm không thể “ủy quyền bằng một dấu tick”

PM có thể yêu cầu Privacy đánh giá một tính năng, nhưng **không vì thế mà bỏ qua nghĩa vụ cập nhật scope và acceptance criteria**. Privacy có thể xác nhận điều kiện hoặc yêu cầu giảm rủi ro, nhưng **không thể thay Engineering bảo đảm payload thật không chứa dữ liệu thừa**. Mỗi điểm bàn giao cần biết **ai quyết định, ai làm, ai kiểm tra và khi nào phải chuyển cấp**.

## 4. RACI: ai chịu trách nhiệm cho quyết định nào?

**RACI** là công cụ phân vai nội bộ: **R** (Responsible — trực tiếp làm), **A** (Accountable — chịu trách nhiệm phê duyệt/kết quả theo cơ chế quản trị), **C** (Consulted — được tham vấn), **I** (Informed — được thông báo). Bảng sau chỉ là **ví dụ tổ chức một nhóm sản phẩm**, không phải tuyên bố trách nhiệm pháp lý bắt buộc.

| Công việc/đầu ra | PM | Privacy/Legal | Engineering/Data | Security | UX/Support |
|---|---|---|---|---|---|
| Xác định bài toán, mục đích sản phẩm và phạm vi tính năng. | **A/R** | C | C | C | C |
| Đánh giá căn cứ xử lý, điều kiện thông báo/đồng ý theo luật. | C | **A/R** theo quy trình nội bộ | C | C | C |
| Chỉ định loại dữ liệu cần thiết trong PRD và review tính tối thiểu. | **A/R** về yêu cầu sản phẩm | C | R về khả thi/schema | C | C |
| Thiết kế API, event, phân quyền, xử lý bản sao và retention job. | C | C | **A/R** trong miền kỹ thuật | C/R an toàn | I |
| Thiết kế giao diện thông báo, lựa chọn và quyền. | **A** về trải nghiệm sản phẩm | C | C | I | **R** về thiết kế/nội dung |
| Đánh giá tác động/privacy risk hoặc PIA/DPIA khi áp dụng. | R về bối cảnh sản phẩm | **A/R** về phương pháp/ý kiến chuyên môn theo phân công | C | C | C |
| Kiểm thử hành vi thực tế, regression và release gating. | **A** về sẵn sàng sản phẩm trong thẩm quyền | C/điều kiện review | **R** về test kỹ thuật | R về test an toàn | R về test UX/quyền |
| Vận hành tiếp nhận yêu cầu quyền và đối soát thực thi. | C/A với các khắc phục thuộc sản phẩm | C | R trong hệ thống liên quan | C | **R** về intake/phản hồi |

Trong thực tế mỗi hoạt động nên có **một người/đơn vị chịu trách nhiệm cuối cùng được chỉ định** theo cơ cấu của doanh nghiệp; khi một ô có nhiều chức năng, cần tách thành quyết định con. RACI **không làm thay** các nghĩa vụ không thể chuyển giao của tổ chức controller/processor hay sự độc lập cần có của một số chức năng.

### Một ví dụ về mâu thuẫn

PM muốn phát hành tính năng dùng điểm AI để phân loại nhân viên; Privacy đánh giá chưa đủ căn cứ và chưa có biện pháp cần thiết. **PM không được tự chuyển trạng thái sang “privacy accepted” chỉ vì deadline kinh doanh.** Cần ghi nhận điểm bất đồng, kiểm tra thẩm quyền quyết định, xử lý yêu cầu chuyên môn và **giảm phạm vi hoặc ngừng phát hành hoạt động** nếu điều kiện bắt buộc chưa đáp ứng.

## 5. Vai trò PM trong toàn vòng đời tính năng

Privacy by Design không phải một cuộc họp duyệt pháp lý ở cuối sprint.

~~~mermaid
flowchart TD
    A["Discovery: mục đích, người dùng, tác động"] --> B["PRD: dữ liệu, người nhận, phạm vi, tiêu chí"]
    B --> C["Design: mặc định, UX, phân quyền, data flow"]
    C --> D["Review: Privacy/Legal/Security/Data/Vendor"]
    D --> E["Build & Test: API, SDK, rights, retention"]
    E --> F{"Release gate đạt theo phạm vi?"}
    F -->|"Chưa"| G["Giảm scope, khắc phục, làm rõ Owner"]
    G --> B
    F -->|"Đạt"| H["Launch: thông báo và vận hành đúng"]
    H --> I["Operate: theo dõi, xử lý quyền, thay đổi"]
    I --> J["Retire: kết thúc mục đích, dữ liệu và tích hợp"]
    I -->|"Mục đích/dữ liệu/AI/vendor đổi"| A
~~~

| Giai đoạn | Trách nhiệm PM | Bằng chứng nên có |
|---|---|---|
| **Discovery** | Đặt vấn đề, xác định người dùng và dữ liệu có thật sự cần. | Problem statement, phương án thay thế ít xâm phạm. |
| **Product requirements** | Ghi mục đích, data scope, ranh giới và hành vi quyền. | PRD, bảng purpose–data–recipient, excluded fields. |
| **UX/Architecture** | Tham gia review mặc định, luồng dữ liệu, lựa chọn, tenant, đối tác. | Flow diagram, wireframe, data contract, access policy. |
| **Implementation** | Không để yêu cầu Privacy bị rơi khỏi backlog khi thay phạm vi. | Ticket AC, code/test review và Owner rõ. |
| **Pre-release** | Thu bằng chứng kiểm thử, xác nhận các điều kiện đã được xử lý. | Release checklist và quyết định có dấu vết. |
| **Operations** | Theo dõi thay đổi mục đích/luồng/bên nhận, hỗ trợ giải quyết vấn đề dữ liệu. | Change log, incident follow-up, DSAR improvements. |
| **Decommission** | Tính đến dữ liệu tồn dư và thông báo khi dừng tính năng. | Data retirement plan, xử lý bản sao/vendor, đối soát. |

**Không phải mỗi thay đổi nhỏ đều cần một bộ hồ sơ lớn.** Mức review phải tương xứng với rủi ro và luật áp dụng, nhưng **một thay đổi nhỏ về code có thể tạo thay đổi lớn về dữ liệu** — ví dụ thêm tracking SDK trong một pull request ít dòng.

## 6. Discovery: đặt câu hỏi trước khi thu dữ liệu

Tại discovery, PM thường dẫn dắt **bài toán người dùng**, đánh giá cơ hội sản phẩm và cách đo thành công. Ở đây phải phân biệt “muốn biết” với “cần xử lý”.

### Mười câu hỏi khởi đầu

1. **Chính xác người dùng muốn đạt điều gì?** Đăng nhập, tiếp tục bài học, được hỗ trợ hay được gợi ý khóa?
2. **Mục đích xử lý nào phục vụ kết quả ấy?** Có nhiều mục đích đáng tách riêng không?
3. **Ai là người có dữ liệu?** Người dùng cá nhân, học viên doanh nghiệp, nhân viên, đối tác hay người thứ ba?
4. **Dữ liệu nào hiện có?** Có quyền dùng nó cho mục đích này hay chỉ đang có vì hoạt động cũ?
5. **Có cách không cần dữ liệu cá nhân hoặc ít dữ liệu hơn không?**
6. **Điều gì xảy ra khi dữ liệu sai hoặc bị hiểu sai?**
7. **Ai sẽ thấy kết quả và họ có thể hành động gì dựa trên đó?**
8. **Nếu người dùng không tham gia hoạt động tùy chọn, giá trị cốt lõi vẫn dùng được không?**
9. **Kết thúc mục đích khi nào và dữ liệu đi đâu sau đó?**
10. **Ai có thể giải thích, sửa sai hoặc phản hồi khi cá nhân thắc mắc?**

### Ví dụ: “giảm tỷ lệ bỏ khóa”

Nhu cầu kinh doanh: tăng số học viên hoàn thành khóa. Có nhiều phương án:

- Gửi lời nhắc theo **ngày đến hạn và trạng thái chưa hoàn thành**.
- Cho học viên chủ động chọn lịch nhắc, không cần lập hồ sơ hành vi sâu.
- Cải thiện trải nghiệm nộp bài bị lỗi, sử dụng log chẩn đoán tối thiểu.
- Tạo điểm dự đoán dựa trên lịch sử hành vi và chuyển cho quản lý.

Các phương án không có **mức dữ liệu, người nhận và tác hại** giống nhau. PM nên so sánh **giá trị tăng thêm** của phương án xâm phạm hơn với **chi phí bảo vệ quyền riêng tư, tính khả thi và rủi ro đối với người học**, thay vì coi mọi dữ liệu có thể thu là yêu cầu mặc định.

## 7. Purpose specification: PM phải viết mục đích đủ cụ thể

Một câu như “Chúng tôi dùng dữ liệu để tối ưu trải nghiệm” không cho Engineering biết cần trường nào, không giúp người học hiểu việc xử lý và không cho Privacy đánh giá giới hạn.

| Mô tả yếu | Cách diễn đạt cụ thể hơn | Cần làm rõ tiếp |
|---|---|---|
| “Cải thiện học tập.” | “Lưu mã bài gần nhất để học viên tiếp tục khóa khi đăng nhập lại.” | Những trường nào, thời hạn, người nhận? |
| “Phân tích hành vi.” | “Ghi nhận mã lỗi nộp bài và phiên bản ứng dụng để phát hiện, sửa lỗi gửi bài.” | Có cần IP/mã người học, lưu trong bao lâu? |
| “Cá nhân hóa bằng AI.” | “Xếp hạng gợi ý khóa dựa trên khóa đã hoàn tất và chủ đề người học chọn.” | Có xử lý suy luận mới, đầu ra và điều kiện nào? |
| “Hỗ trợ doanh nghiệp.” | “Cung cấp báo cáo trạng thái hoàn thành các khóa do doanh nghiệp phân công cho quản trị viên có quyền.” | Phạm vi tenant, cột báo cáo và đối tượng được nhận? |
| “Liên hệ khi cần.” | “Gửi thông báo thay đổi bảo mật quan trọng tới tài khoản liên quan.” | Tách thông báo dịch vụ khỏi tiếp thị tùy chọn. |

**PM đề xuất mục đích dựa trên nhu cầu sản phẩm**; bộ phận có thẩm quyền phải đánh giá căn cứ, điều kiện xử lý và việc dùng tiếp dữ liệu. Không tự gắn mục đích mới vào dữ liệu cũ chỉ vì có thể tạo giá trị kinh doanh.

### Nhiều chức năng trên một loại dữ liệu

Một email người học có thể dùng để đăng nhập, gửi hóa đơn, cảnh báo bảo mật và bản tin tiếp thị. PM cần **tách các hoạt động khác nhau đáng kể**, xác định nguồn và trạng thái lựa chọn phù hợp; không dùng một purpose ID kiểu `ALL_BUSINESS_USES` cho mọi hoạt động.

## 8. Data minimization: PM quyết định những gì không cần thu

Nhóm kỹ thuật thường hỏi “điền những trường nào vào schema?”. PM phải trả lời bằng **mục đích và điều kiện cần thiết**, thay vì “để sẵn hết cho tương lai”.

### Ma trận tối thiểu hóa cho tính năng tiếp tục học

| Dữ liệu đề xuất | Có cần cho mục đích này? | Lý do và hướng xử lý |
|---|---|---|
| Mã học viên trong ngữ cảnh tài khoản | Có thể cần. | Liên kết đúng tiến độ với người dùng; phân quyền backend. |
| Mã khóa và bài gần nhất | Cần. | Xác định điểm cần tiếp tục. |
| Trạng thái hoàn thành | Cần khi chức năng yêu cầu. | Không gửi nhắc học sai khi bài đã hoàn tất. |
| Email người học | Không nhất thiết trong API tiếp tục học. | Có thể dùng riêng tại hệ thống xác thực hoặc thông báo khi có mục đích tương ứng. |
| Điểm kiểm tra từng câu | Không cần cho việc mở lại bài gần nhất. | Giữ ở luồng đánh giá học tập riêng nếu có căn cứ. |
| Số điện thoại | Không cần nếu không dùng cho chức năng. | Không bắt nhập “phòng khi cần”. |
| GPS chi tiết | Không cần cho tình huống mô tả. | Không thu. |
| Lịch nhấp chuột từng giây | Không cần cho việc nhớ vị trí bài. | Chỉ cân nhắc telemetry tối thiểu nếu có mục đích riêng được đánh giá. |
| Nội dung ticket hỗ trợ | Không cần. | Không trộn dữ liệu hỗ trợ vào hồ sơ tiến độ. |

**Tối thiểu hóa không chỉ là số trường**: còn có tần suất thu, thời gian quan sát, độ chính xác, số bản ghi, mức định danh, số bản sao và số người nhận. PM nên hỏi “nếu bỏ trường này thì chức năng thất bại ở bước nào?” rồi yêu cầu bằng chứng.

### Đừng nhầm giảm trường với bỏ kiểm soát an toàn

Một số log bảo mật có thể cần được xử lý theo căn cứ và mục đích riêng để bảo vệ tài khoản. PM không nên yêu cầu “xóa tất cả log vì privacy” mà không đánh giá nhu cầu an ninh. Thay vào đó, phối hợp Security xác định **thành phần cần thiết, thời hạn, quyền truy cập và tách mục đích**.

## 9. Luồng dữ liệu: PM phải biết dữ liệu đến đâu

Một sơ đồ chỉ có “Frontend → Backend → Database” không đủ khi quyết định một hoạt động liên quan cá nhân.

~~~mermaid
flowchart LR
    U["Người học B2C/B2B"] --> APP["Web/App"]
    APP --> AUTH["Identity"]
    APP --> LEARN["Learning: tiến độ"]
    LEARN --> DB["Learning DB"]
    LEARN --> EVT["Event theo schema giới hạn"]
    EVT --> BI["Warehouse / báo cáo"]
    LEARN --> NOTIF["Notification"]
    NOTIF --> VENDOR["Email vendor"]
    LEARN --> RIGHTS["Rights & retention workflow"]
    DB --> RIGHTS
    BI --> RIGHTS
    VENDOR --> RIGHTS
    RIGHTS --> EVID["Đối soát và bằng chứng"]
~~~

Với từng mũi tên, PM nên hiểu:

- **Dữ liệu nào** thực sự đi qua, không chỉ tên dịch vụ.
- **Mục đích và người nhận** có được đánh giá chưa, có bên thứ ba hoặc nhà thầu phụ không?
- **Nguồn dữ liệu và chủ thể** có thuộc B2C, chương trình B2B, nhân viên hoặc bên thứ ba không?
- **Có bản sao/dữ liệu dẫn xuất** ở cache, BI, search index, export, backup hoặc model không?
- **Thời hạn/tiêu chí lưu** và cơ chế xử lý khi hết hạn là gì?
- **Yêu cầu quyền** của cá nhân sẽ tới được hệ thống/đối tác nào?
- **Ai sở hữu luồng** và kiểm chứng khi thêm consumer mới?

**Không phải PM phải quản lý mọi bảng database.** Nhưng PM cần yêu cầu có **data inventory/lineage đủ tin cậy** và người chịu trách nhiệm khi việc xử lý mới có ảnh hưởng tới sản phẩm hoặc người dùng.

## 10. Privacy by Default: các trạng thái ban đầu do Product quyết định

Một thiết kế có thể cho phép người dùng chỉnh quyền, nhưng **cấu hình mặc định** lại xử lý nhiều dữ liệu hơn họ mong đợi.

| Điểm thiết kế | Mặc định có vấn đề | Hướng PM cần yêu cầu kiểm tra |
|---|---|---|
| **Đăng ký** | Số điện thoại bắt buộc dù chỉ cần email. | Trường nào thật sự cần cho dịch vụ? |
| **Hồ sơ học viên** | Mới tạo tài khoản đã công khai danh sách khóa. | Mức hiển thị cần thiết, quyền và lựa chọn mở rộng. |
| **Marketing** | Checkbox đăng ký bản tin bật sẵn trong hoạt động cần hành động khẳng định. | Tách hoạt động tùy chọn, điều kiện đồng ý và mặc định phù hợp. |
| **SDK analytics** | Tải công cụ tùy chọn trước khi xử lý điều kiện cần thiết. | Gate theo trạng thái/căn cứ thực sự và test network. |
| **Báo cáo B2B** | Mọi quản trị viên thấy mọi khóa của người cùng email doanh nghiệp. | Scope theo tenant/chương trình, kiểm thử quyền backend. |
| **Thông báo push/email** | Hiện điểm số hoặc nội dung nhạy cảm ngoài màn hình khóa. | Giảm nội dung; vào ứng dụng có xác thực để xem chi tiết. |
| **Export** | Xuất toàn bộ object “để tiện phân tích”. | Chỉ xuất trường có mục đích và người nhận được phê duyệt. |

**Privacy by Default không có nghĩa tắt mọi tính năng cốt lõi.** Một xử lý cần cho dịch vụ vẫn có thể diễn ra khi điều kiện và căn cứ thực sự phù hợp. Mục tiêu là tránh **tự mở rộng thu thập, chia sẻ và theo dõi không cần thiết** khi người dùng chưa lựa chọn.

## 11. Minh bạch và consent: PM chịu trách nhiệm về trải nghiệm có ý nghĩa

Thông báo quyền riêng tư cần được **viết đúng với sản phẩm và tìm thấy đúng lúc**. PM phối hợp UX, Content, Privacy/Legal để xác định nơi đặt thông tin, bản ngắn, bản chi tiết, hành trình lựa chọn và kết quả thực thi.

### Không đồng nhất những hành động khác nhau

| Hành động của người dùng | Ý nghĩa cần kiểm tra | Lỗi Product nên tránh |
|---|---|---|
| Mở trang thông báo. | Đang tìm hiểu thông tin. | Ghi nhận thành đồng ý dùng dữ liệu cho mục đích tùy chọn. |
| Xác nhận đã đọc. | Có thể là bước ghi nhận đọc tùy quy trình. | Coi là sự đồng ý hợp lệ đối với mọi hoạt động. |
| Bật lựa chọn nhận bản tin. | Có thể là tín hiệu tham gia mục đích tiếp thị khi đáp ứng điều kiện luật. | Gộp với tạo tài khoản hoặc chia sẻ đối tác không liên quan. |
| Rút đồng ý. | Thay đổi hiệu lực đối với hoạt động dựa trên đồng ý. | Chỉ tắt UI trong khi queue/vendor tiếp tục gửi. |
| Đóng tài khoản. | Kết thúc hoặc vô hiệu hóa một quan hệ sử dụng. | Hứa xóa ngay mọi dữ liệu mà chưa xem nghĩa vụ lưu và hệ thống phụ. |

### Câu hỏi PM cần đưa vào UX review

1. Người dùng có hiểu **mục đích, loại dữ liệu, bên nhận, thời hạn/tiêu chí và lựa chọn** cần biết theo luật không?
2. Thông tin có xuất hiện **trước quyết định** khi điều kiện xử lý yêu cầu không?
3. Người dùng có thể **từ chối hoạt động tùy chọn** mà không bị thao túng hoặc mất dịch vụ cốt lõi không phù hợp?
4. Nhãn nút có phản ánh đúng thao tác thực tế không?
5. Có hỗ trợ khả năng tiếp cận, ngôn ngữ, thiết bị và người dùng B2B?
6. Nếu dữ liệu không chính xác, người dùng tìm đường sửa hoặc hỏi ở đâu?

**Không đo thành công bằng tỷ lệ “Đồng ý tất cả”.** Một người hiểu đủ và chọn từ chối có thể là bằng chứng trải nghiệm lựa chọn đang hoạt động đúng.

## 12. B2B/B2C: PM bảo vệ ranh giới giữa các ngữ cảnh

Nền tảng LearnHub có thể có người học sử dụng **tài khoản cá nhân** và đồng thời tham gia **khóa do doanh nghiệp phân công**. Một email hoặc ID trùng nhau không khiến mọi dữ liệu trở thành dữ liệu được phép báo cáo cho doanh nghiệp.

| Luồng | Mục đích và người nhận cần xác định | Vấn đề PM phải ngăn |
|---|---|---|
| Khóa người học tự mua. | Cung cấp dịch vụ học cá nhân và các hoạt động liên quan đã đánh giá. | Tự đưa lịch sử này vào báo cáo của doanh nghiệp. |
| Khóa do doanh nghiệp A phân công. | Hoạt động đào tạo theo bối cảnh/quan hệ được xác định. | Báo cáo vượt chương trình hoặc người nhận không có quyền. |
| Ticket hỗ trợ riêng tư. | Giải quyết yêu cầu người học. | Gửi nội dung ticket cho quản lý như báo cáo tiến độ. |
| Log đăng nhập an toàn. | Bảo vệ tài khoản/điều tra theo mục đích phù hợp. | Dùng để chấm năng suất ngoài mục đích đã đánh giá. |
| Điểm AI nguy cơ bỏ học. | Mục đích suy luận mới nếu triển khai. | Chuyển thành nhãn nhân sự hoặc quyết định ảnh hưởng cơ hội. |

### Acceptance criteria cần có

- Quản trị viên doanh nghiệp A chỉ truy cập **dữ liệu được phân quyền theo tenant và chương trình**, không chỉ theo email.
- Backend phải kiểm tra quyền **record-level**, kể cả khi client thay `tenant_id` hay `learner_id`.
- Export và dashboard dùng cùng phạm vi quyền; không có “lối tắt” SELECT toàn bộ khi tải CSV.
- Dữ liệu hỗ trợ, B2C và hồ sơ suy luận không được tự ghép vào báo cáo.
- Nội dung giải thích cho người học và quản trị viên phải đúng với luồng chia sẻ đã được xác minh.

**Quan hệ giữa các tổ chức** cần được Privacy/Legal và các Owner xác định theo từng hoạt động. PM không nên giải thích với người học rằng “doanh nghiệp mua dịch vụ nên có toàn quyền dữ liệu” vì điều đó có thể sai về cả phạm vi kỹ thuật lẫn nghĩa vụ pháp lý.

## 13. Quyền của chủ thể: PM phải thiết kế khả năng thực thi

Một trang thông báo nói “bạn có thể truy cập, sửa hoặc xóa dữ liệu” không đủ nếu sản phẩm không có **kênh tiếp nhận, hệ thống truy xuất, xử lý ngoại lệ và cập nhật trạng thái**.

### Hành trình điển hình

1. Người có dữ liệu gửi yêu cầu qua cài đặt, email, Support hoặc kênh liên quan.
2. Hệ thống ghi nhận mốc nhận, liên kết các yêu cầu cùng người khi đã xác minh phù hợp.
3. Đơn vị có thẩm quyền đánh giá danh tính, phạm vi quyền, căn cứ và ngoại lệ.
4. Engineering/Data xác định dữ liệu ở hệ thống chính, cache, kho phân tích, AI và nhà cung cấp.
5. Quy trình thực hiện theo điều kiện áp dụng và đối soát bằng chứng.
6. Nhóm phản hồi giải thích kết quả chính xác, bao gồm phần còn chờ hoặc giữ hợp lệ khi cần.

### PM phải làm gì?

| Trách nhiệm PM | Ví dụ quyết định thiết kế |
|---|---|
| **Có đường đi hợp lý** | Quyền riêng tư trong tài khoản; phương án cho người đã khóa hoặc đóng tài khoản. |
| **Không thu thêm quá mức để tiếp nhận** | Form không bắt tải giấy tờ cho mọi thắc mắc; xác minh tương xứng trước tác vụ nhạy cảm. |
| **Dữ liệu có thể truy vết** | Feature mới có data lineage và Owner rõ, giúp tìm bản ghi khi có yêu cầu. |
| **Không phá hủy khả năng xử lý yêu cầu khác** | Nếu một người vừa yêu cầu xuất dữ liệu vừa xóa tài khoản, điều phối trước khi thực thi theo luật/quy trình. |
| **Trạng thái thực chất** | Phân biệt “đã nhận”, “đang xử lý”, “hoàn tất một phần” và “đã có bằng chứng”. |
| **Kiểm tra đối tác** | API/vendor hỗ trợ các yêu cầu thuộc phạm vi nghĩa vụ và hợp đồng. |

**Thời hạn phản hồi phụ thuộc luật áp dụng**. PM không tự công bố một số ngày “chuẩn toàn cầu”; thay vào đó giúp Product Operations có trường deadline, Owner và cơ chế cảnh báo dựa trên đánh giá đúng.

## 14. Retention và xóa: trách nhiệm Product không kết thúc ở database

Khi PM đề xuất một trường dữ liệu mới, cũng phải hỏi **khi nào mục đích kết thúc** và **điều gì xảy ra với các bản sao**.

| Nhóm dữ liệu | Mục đích ví dụ | Quy tắc cần được làm rõ trước phát hành |
|---|---|---|
| Hồ sơ tài khoản | Duy trì tài khoản và truy cập. | Điều kiện hoạt động/kết thúc, ngoại lệ hợp lệ, đường xóa/đóng. |
| Tiến độ học | Tiếp tục học, chứng nhận/chương trình. | Mốc kết thúc khóa/chương trình và thời hạn theo mục đích đã xác định. |
| Chứng từ giao dịch | Thanh toán, hoàn tiền và nghĩa vụ hồ sơ. | Nghĩa vụ/tiêu chí lưu riêng, không dùng để giữ toàn bộ hồ sơ vô hạn. |
| Log an toàn | Bảo vệ tài khoản và phát hiện sự cố. | Mốc lưu, thời hạn/tiêu chí, quyền và ngoại lệ điều tra hợp lệ. |
| Ticket hỗ trợ | Giải quyết yêu cầu. | Mốc đóng, nội dung/tệp đính kèm, nhà cung cấp và thời hạn. |
| Sự kiện analytics | Đo trải nghiệm theo mục đích đã đánh giá. | Mức định danh, thời hạn, retention ở warehouse và SDK. |
| Đầu ra AI | Gợi ý/dự đoán theo mục đích riêng. | Hạn của đầu vào/đầu ra, người nhận và chính sách cập nhật kết quả lỗi thời. |

### PM cần tránh hai lời hứa sai

- **“Chúng tôi xóa ngay toàn bộ dữ liệu khi đóng tài khoản.”** Có thể sai nếu còn chứng từ cần giữ hợp lệ hoặc bản sao trong các hệ thống có quy trình riêng.
- **“Chúng tôi giữ mọi thứ vì có nghĩa vụ pháp lý.”** Ngoại lệ cụ thể không tự cho phép giữ mọi dữ liệu ngoài mục đích.

**Đầu ra Product cần có:** danh sách loại dữ liệu, mốc tính, thời hạn hoặc tiêu chí đã được Owner/pháp lý phê duyệt, các hệ thống và bên nhận, điều kiện ngoại lệ, hành động hết hạn và cách xác nhận. Engineering hiện thực hóa job; PM theo dõi tính đầy đủ của yêu cầu và bằng chứng phát hành.

## 15. Nhà cung cấp, SDK và đối tác: không có “hộp đen” trong Product scope

PM thường đề xuất tích hợp để ra mắt nhanh: email, analytics, chat, payment, AI, CRM. Nhưng mỗi nhà cung cấp có thể tạo **bên nhận mới, quyền truy cập mới, dữ liệu dẫn xuất và điều kiện lưu giữ riêng**.

### Checklist câu hỏi trước tích hợp

1. **Chúng ta thuê nhà cung cấp để đạt mục đích nào?**
2. **Chính xác trường nào đi qua?** Có cần toàn bộ hồ sơ hay chỉ email đích và mã thông báo?
3. **Nhà cung cấp có dùng dữ liệu cho mục đích riêng** hoặc huấn luyện mô hình không?
4. **Vai trò controller/processor** và nghĩa vụ hợp đồng theo từng hoạt động đã được xác định chưa?
5. **Dữ liệu được lưu/xử lý tại đâu**, có bên xử lý phụ hoặc chuyển dữ liệu cần đánh giá không?
6. **Cách hạn chế quyền, giữ/xóa/trả dữ liệu và xác nhận thực thi** là gì?
7. **Khi xảy ra sự cố hoặc privacy request**, ai phối hợp, qua kênh nào?
8. **SDK có tự kích hoạt event**, gửi IP/ID/cookie ngoài những gì PRD mô tả không?

### Một ví dụ phạm vi payload

Để gửi email nhắc học, vendor có thể cần:

~~~json
{
  "template_id": "course_due_reminder_v1",
  "destination_ref": "verified_email_destination",
  "course_display_name": "Khoa hoc Bao ve du lieu",
  "due_label": "Theo han cua chuong trinh"
}
~~~

Đây là dữ liệu giả định. Vendor **không mặc định cần** điểm bài kiểm tra, địa chỉ nhà, ticket hỗ trợ, toàn bộ tiến độ hoặc nhãn AI. Cần xem nội dung email trên màn hình khóa/preview cũng có thể lộ thông tin riêng tư hay không.

**PM không tự ký thay Legal/Procurement**, nhưng không nên thêm SDK vào backlog “đã chốt” trước khi xác định luồng dữ liệu và các điều kiện review quan trọng.

## 16. Analytics và thử nghiệm sản phẩm: đo giá trị mà không thu thập mọi thứ

PM cần đo hiệu quả tính năng, nhưng một câu “track tất cả để sau còn phân tích” thường tạo dữ liệu hành vi chi tiết không có mục đích đủ cụ thể.

| Câu hỏi Product | Dữ liệu có thể đủ trong một thiết kế | Rủi ro của phương án quá rộng |
|---|---|---|
| Bao nhiêu người hoàn tất khóa? | Số hoàn thành theo chương trình/kỳ phù hợp; có thể tổng hợp. | Thu từng click và lịch sử điều hướng dù không cần. |
| Bước nào của nộp bài lỗi nhiều? | Mã lỗi, bước, phiên bản app, thời điểm và mã tương quan có giới hạn. | Ghi toàn bộ nội dung bài làm và thông tin xác thực vào log. |
| Bao nhiêu lời nhắc được gửi thành công? | Mã template, trạng thái gửi, sự kiện lỗi cần thiết. | Nhân bản toàn bộ hồ sơ học viên sang vendor analytics. |
| Người dùng có tìm được thông báo quyền riêng tư không? | Kết quả test task/findability và phản hồi đã giảm định danh. | Theo dõi toàn bộ chuyển động chuột/ghi video không cần thiết. |
| A/B layout nào giúp học viên hiểu lựa chọn hơn? | Comprehension/choice clarity từ nghiên cứu phù hợp. | Tối ưu tỷ lệ nhấn “Đồng ý tất cả” thay vì hiểu đúng. |

### Đề bài tốt cho đội Analytics

> “Chúng ta muốn biết tỷ lệ nộp bài thành công theo phiên bản ứng dụng trong phạm vi một đợt phát hành, để giảm lỗi. Hãy đề xuất **event tối thiểu**, thời hạn phù hợp, độ định danh cần thiết và cách tránh thu nội dung bài làm. Mọi SDK/consumer mới phải được đánh giá theo mục đích.”

**A/B testing** không miễn nghĩa vụ minh bạch hoặc lựa chọn. Không tạo một nhánh cố tình thiếu thông tin bắt buộc hay có dark patterns để làm nhóm đối chứng.

## 17. AI và profiling: PM phải nhìn tới hậu quả của kết quả

Với AI, dữ liệu cá nhân không chỉ là các trường đầu vào: **đầu ra suy luận, nhãn phân loại và điểm dự đoán** có thể gắn với người và ảnh hưởng cách họ được đối xử.

### Kịch bản: điểm nguy cơ bỏ học

Một điểm dự đoán có thể được dùng để:

- Đề xuất bài học hoặc lời nhắc **trực tiếp cho người học**.
- Gợi ý cho tư vấn viên hỗ trợ học tập trong phạm vi đã đánh giá.
- Đưa vào báo cáo doanh nghiệp hoặc đánh giá nhân viên.

Ba cách dùng khác nhau về **người nhận, hệ quả, mục đích và rủi ro**. PM không được mặc định rằng người mua dịch vụ được quyền nhận mọi điểm AI.

### Các câu hỏi PM cần đưa vào review mô hình

1. **Mục đích và đầu ra cụ thể:** dự đoán để hỗ trợ hay để quyết định cơ hội?
2. **Nguồn dữ liệu:** có dùng ticket hỗ trợ, hành vi riêng tư hoặc dữ liệu đã thu cho mục đích khác không?
3. **Tính cần thiết:** có mô hình đơn giản hơn ít dữ liệu nhưng đủ giá trị không?
4. **Sai lệch và độ tin cậy:** dữ liệu đầu vào có lỗi, mô hình có thể đánh giá sai nhóm người nào?
5. **Cách giải thích:** có thể nói đúng tín hiệu/giới hạn, tránh bịa quan hệ nhân quả không?
6. **Bên nhận:** ai thấy kết quả, có quyền dùng để ra quyết định gì?
7. **Quyền và phản hồi:** người học sửa dữ liệu sai, hỏi về kết quả hoặc yêu cầu xem xét như thế nào khi áp dụng?
8. **Retention:** thời hạn đầu vào, dữ liệu dẫn xuất, tập huấn luyện và log suy luận?
9. **Thay đổi mô hình:** model mới có thay mục đích, đặc trưng hoặc tác động không?
10. **PIA/DPIA:** có cần đánh giá bổ sung trước khi triển khai theo luật và mức rủi ro không?

Không diễn đạt một dự đoán là sự thật: “Người học sẽ bỏ khóa vì thiếu kỷ luật” không được suy ra từ điểm nguy cơ. **Tương quan, tầm quan trọng của đặc trưng và nguyên nhân** là những khái niệm khác nhau.

## 18. Risk assessment, PIA/DPIA: PM làm đầu bài và theo dõi biện pháp

Khi một tính năng có thể tác động đáng kể tới cá nhân, PM cần đưa đầy đủ facts để nhóm có thẩm quyền **đánh giá rủi ro Privacy và nghĩa vụ PIA/DPIA**. PM không nên tự gắn nhãn “low risk” vì không có dữ liệu tài chính.

### Những dấu hiệu cần chuyển cấp đánh giá

| Dấu hiệu | Vì sao cần xem kỹ? | Đầu vào PM cần cung cấp |
|---|---|---|
| Dùng dữ liệu có mức bảo vệ đặc biệt theo luật. | Có thể tăng rủi ro tổn thương hoặc yêu cầu điều kiện riêng. | Nhóm dữ liệu, nguồn, mục đích, người nhận, số chủ thể. |
| Xử lý dữ liệu trẻ em/nhóm có quan hệ lệ thuộc. | Khả năng hiểu, lựa chọn và hậu quả khác biệt. | Hành trình người dùng, tư cách đại diện, hệ quả. |
| Theo dõi hành vi quy mô hoặc tần suất lớn. | Tạo hồ sơ chi tiết, mất tự chủ hoặc tác động tích lũy. | Event schema, thời gian quan sát, mức định danh, retention. |
| AI tạo hồ sơ hoặc kết quả ảnh hưởng cơ hội. | Có thể suy luận sai, gán nhãn, phân biệt đối xử. | Model purpose, feature sources, outputs, người ra quyết định. |
| Chia sẻ dữ liệu mới cho quản lý B2B hoặc đối tác. | Quyền lực và mục đích người nhận có thể khác. | Tenant/program scope, data contract, vai trò bên nhận. |
| Liên kết dữ liệu nhiều nguồn. | Tăng khả năng tái nhận diện hoặc phát hiện thông tin không dự kiến. | Data lineage, khóa liên kết, đầu ra dẫn xuất. |
| Giữ dữ liệu lâu hoặc khó xóa. | Hồ sơ tồn dư và rủi ro dùng lại. | Retention policy, bản sao, backup và vendor. |

Những dấu hiệu này là **gợi ý sàng lọc**, không phải một danh sách tự quyết định DPIA bắt buộc. Cần đánh giá theo luật thực sự áp dụng.

### PM phải làm gì sau buổi review?

- Ghi từng **risk scenario** bằng đường dẫn gây hại đến con người, không chỉ “rò rỉ dữ liệu cao”.
- Chuyển biện pháp thành **ticket có Owner và acceptance criteria**.
- Cập nhật phạm vi, thiết kế hoặc roadmap nếu biện pháp ảnh hưởng cách vận hành.
- Xác định **bằng chứng cần xem trước launch**; khi thiếu kiểm thử, không tự xem là “đã khắc phục”.
- Nếu còn rủi ro hoặc thiếu điều kiện bắt buộc, **chuyển cấp tới đúng người có thẩm quyền**; không dùng deadline để bỏ qua.

## 19. PRD Privacy: biến yêu cầu mơ hồ thành hồ sơ có thể thực thi

Trong PRD hoặc một tài liệu tương đương, PM không cần sao chép toàn bộ chính sách pháp luật, nhưng phải ghi **sự thật về sản phẩm** và mở chỗ cho đánh giá chuyên môn.

### Các trường tối thiểu đề xuất

1. **Problem & expected value:** người dùng đang gặp khó khăn gì, chỉ số kết quả nào?
2. **Purpose ID và mô tả:** tính năng xử lý dữ liệu để làm gì; phân tách mục đích cần thiết.
3. **Data subjects:** nhóm chủ thể (B2C/B2B/nhân viên/người thứ ba).
4. **Data categories và nguồn:** thu trực tiếp, quan sát, lấy từ bên khác, suy luận; trường bắt buộc/tùy chọn.
5. **Excluded by design:** dữ liệu đã xem là không cần cho mục đích này.
6. **Recipients/access:** ai có thể đọc, báo cáo cho tổ chức nào, quyền theo tenant/chương trình.
7. **Legal/Privacy review:** căn cứ/điều kiện còn cần xác minh, Owner và quyết định.
8. **Notice/choice UX:** nội dung thông báo, thời điểm, lựa chọn và thay đổi/rút lại khi áp dụng.
9. **Retention & rights:** thời hạn hoặc tiêu chí, mốc tính, bản sao, đường thực hiện quyền.
10. **Vendor/AI/transfer:** hệ thống bên ngoài, dữ liệu dẫn xuất, rủi ro và điểm review.
11. **Tests/metrics:** bằng chứng cần có, tiêu chí chặn phát hành, chỉ số theo dõi.
12. **Change triggers:** thêm field, consumer, model, mục đích hoặc thời hạn.

### Mẫu YAML của một hồ sơ tính năng

~~~yaml
feature_id: LEARN_REMINDER_01
service_name: SECURITY_DATA_PROTECTION_PRIVACY
document_status: DRAFT_NOT_FOR_RELEASE
product_owner: learning_product_team
user_problem: learner_needs_reminder_for_assigned_course_deadline
business_goal: improve_course_completion
processing_purposes:
  - id: ASSIGNED_COURSE_REMINDER
    description: notify_learner_before_assigned_course_due_date
data_subject_groups:
  - learner_in_assigned_program
data_categories_required:
  - learner_reference
  - assigned_course_reference
  - course_due_date
  - completion_state
excluded_from_this_purpose:
  - precise_location
  - support_ticket_content
  - raw_keystrokes
  - external_employment_profile
recipients:
  - authorized_notification_service
  - approved_delivery_provider_minimum_fields
b2b_scope: assigned_program_only
privacy_default: do_not_expand_optional_tracking
legal_basis_review: PENDING_LEGAL_PRIVACY_ASSESSMENT
notice_review: PENDING
retention_policy_ref: TO_BE_APPROVED
rights_workflow_ref: PRIVACY_REQUESTS
vendor_review: PENDING_IF_EXTERNAL_SERVICE
data_owner: learning_data_owner
acceptance_tests:
  - no_cross_tenant_export
  - no_unapproved_fields_in_payload
  - correct_reminder_condition
  - retention_and_rights_workflows_verified
release_gate: BLOCK_UNTIL_REQUIRED_REVIEWS_AND_TESTS_PASS
review_triggers:
  - add_field
  - add_recipient
  - new_ai_feature
  - material_purpose_change
  - retention_change
~~~

Các trường `PENDING`, `TO_BE_APPROVED` và `DRAFT_NOT_FOR_RELEASE` thể hiện **chưa hoàn thành đánh giá**; đừng dùng mẫu giả định này làm cấu hình chạy thật. Mã mục đích là công cụ truy vết, **không tự tạo căn cứ xử lý**.

## 20. Backlog và user stories: Privacy không phải “nice to have”

Đưa yêu cầu vào backlog chỉ hữu ích khi có Owner, mức ưu tiên và **tiêu chí kiểm thử được**.

### User story ví dụ

> Là một học viên, tôi muốn nhận lời nhắc trước hạn khóa được phân công để không bỏ lỡ thời hạn hoàn thành.

Nếu chỉ có acceptance criteria “gửi được email” thì chưa đủ.

| ID | Acceptance criterion | Kiểm tra |
|---|---|---|
| **AC-PM-01** | Chỉ học viên thuộc chương trình được phân công có liên quan được chọn cho lời nhắc. | Dataset thử có B2B/B2C và tenant khác nhau. |
| **AC-PM-02** | Điều kiện nhắc dựa trên hạn và trạng thái hoàn thành đã xác định. | Test đúng/sai và đồng bộ tiến độ bị trễ. |
| **AC-PM-03** | API/event gửi vendor không chứa dữ liệu ngoài allowlist. | Inspect payload và network traces đã che dữ liệu riêng. |
| **AC-PM-04** | Người nhận được xác định theo kênh và quyền đã phê duyệt. | Test gửi sai tài khoản, sai tenant, sai template. |
| **AC-PM-05** | Nội dung thông báo không làm lộ điểm hoặc dữ liệu nhạy cảm trong preview ngoài ứng dụng. | UX/security test trên thiết bị mục tiêu. |
| **AC-PM-06** | Có retention policy được xác nhận cho trạng thái gửi và bản sao. | Kiểm tra job, TTL/đối tác và Owner. |
| **AC-PM-07** | Có kênh phản hồi khi tiến độ sai và workflow liên quan. | End-to-end test sửa tiến độ và đồng bộ. |
| **AC-PM-08** | Mọi hoạt động phụ thuộc lựa chọn tùy chọn được gate theo trạng thái thực tế khi cần. | Test từ chối/rút lựa chọn, queue và vendor. |
| **AC-PM-09** | Việc thêm điểm AI hoặc bên nhận mới kích hoạt review trước khi thay đổi. | Review trigger trong quy trình thay schema/phạm vi. |

### Định nghĩa “Done”

“Done” không chỉ có code chạy. Với tính năng xử lý dữ liệu cá nhân, cần chứng minh **mục đích và phạm vi đã được làm rõ, điều kiện bắt buộc đã được review, quyền và mặc định được kiểm thử, luồng dữ liệu khớp tài liệu và không có blocker chưa được giải quyết**. Mức chứng cứ phải tương xứng với hoạt động và quy trình tổ chức.

## 21. Release gate: PM quyết định readiness trong phạm vi được giao

PM thường chịu áp lực ra mắt, nhưng không nên chuyển sự không chắc chắn của quyền riêng tư thành một câu “đội khác xử lý sau”.

### Một cổng kiểm tra mẫu

~~~mermaid
flowchart TD
    A["Feature ready for release review"] --> B{"Purpose, data scope và Owner rõ?"}
    B -->|"Chưa"| HOLD["Chặn scope rủi ro, bổ sung thông tin"]
    B -->|"Rồi"| C{"Legal/Privacy conditions được xử lý?"}
    C -->|"Chưa"| HOLD
    C -->|"Rồi"| D{"API, quyền, UX, SDK, retention tests PASS?"}
    D -->|"Chưa"| HOLD
    D -->|"Rồi"| E{"Vendor/AI và rủi ro còn lại đã được review nếu áp dụng?"}
    E -->|"Chưa"| HOLD
    E -->|"Rồi"| F["Phát hành theo quyết định có thẩm quyền"]
    F --> G["Monitoring, quyền cá nhân và change review"]
    HOLD --> H["Sửa thiết kế hoặc giảm phạm vi"]
    H --> A
~~~

**Không phải PM một mình phê duyệt tính hợp pháp.** PM có thể quyết định bỏ một module, ẩn một tính năng hoặc hoãn release trong phạm vi thẩm quyền, đồng thời điều phối để các đầu mối chuyên môn xác nhận điều kiện. Một “risk acceptance” nội bộ không thể thay thế một yêu cầu bắt buộc theo luật.

### Khi deadline xung đột với kiểm soát

PM có thể xem các lựa chọn:

- **Bỏ hạng mục rủi ro khỏi release**: ví dụ gửi lời nhắc bằng quy tắc đơn giản, hoãn điểm AI.
- **Giảm dữ liệu và người nhận**: không xuất dữ liệu suy luận cho doanh nghiệp khi chưa đánh giá.
- **Đổi nhà cung cấp hoặc luồng kỹ thuật** nếu payload không thể giảm đúng mức.
- **Bổ sung review/kiểm thử** trước khi bật tính năng, dùng feature flag nếu bảo đảm không có xử lý ngoài phạm vi ở trạng thái tắt.
- **Chưa phát hành hoạt động** khi điều kiện pháp lý hoặc bảo vệ cá nhân chưa được đáp ứng.

“Feature flag off” chưa đủ nếu SDK đã được tải và thu dữ liệu trước khi người dùng bật tính năng.

## 22. Tác hại với cá nhân: PM cần đưa vào quyết định giá trị sản phẩm

Một tính năng “đúng kỹ thuật” vẫn có thể gây tác hại do **suy luận sai hoặc người có quyền dùng dữ liệu ngoài bối cảnh**.

| Hoạt động sản phẩm | Tác hại có thể có với cá nhân | Vai trò của PM |
|---|---|---|
| Điểm AI nguy cơ bỏ học gửi quản lý doanh nghiệp. | Gán nhãn sai, mất cơ hội đào tạo hoặc bị đánh giá bất lợi. | Xem lại mục đích, bên nhận, độ bất định, cơ chế sửa và giới hạn sử dụng. |
| Dashboard theo nhóm rất nhỏ. | Tái nhận diện từ số liệu tổng hợp, tiết lộ tiến độ cá nhân. | Yêu cầu đánh giá ngưỡng nhóm/quyền và tình huống suy diễn. |
| SDK hành vi ghi mỗi thao tác. | Giám sát vượt kỳ vọng, mất tự chủ, ngại tương tác. | Giảm event, thời hạn, mức định danh, kiểm tra mục đích và thông báo. |
| Dữ liệu hỗ trợ chuyển sang marketing. | Bị nhắm chọn từ thông tin riêng tư; ngại nhờ hỗ trợ. | Xác định mục đích mới và đánh giá tính phù hợp trước khi sử dụng. |
| Từ chối yêu cầu quyền vì sai kênh. | Mất khả năng tiếp cận, sửa/xóa hoặc kiểm soát dữ liệu. | Thiết kế intake đa kênh và chuyển đúng tuyến khi cần. |
| Không xóa điểm suy luận lỗi thời. | Hồ sơ sai tiếp tục lan truyền, tác hại kéo dài. | Yêu cầu data lineage, cập nhật kết quả và retention. |

**Rủi ro đối với công ty** (doanh thu, tiền phạt, danh tiếng) không thay thế **rủi ro đối với cá nhân** (an toàn, cơ hội, danh dự, tâm lý, quyền tự chủ). PM phải bảo đảm người đánh giá nhìn đủ cả hai, không chọn tính năng chỉ vì chi phí tổ chức thấy thấp.

## 23. Khi có incident, yêu cầu quyền hoặc phản hồi người dùng

PM không nhất thiết là Incident Commander, DPO hoặc người trả lời DSAR, nhưng tính năng và quyết định của PM có thể **tạo ra hoặc giảm rủi ro**.

### Khi phát hiện sai lệch xử lý

Ví dụ hệ thống gửi tiến độ B2C vào báo cáo B2B. PM cần:

1. Phối hợp Security/Incident Response/Privacy theo quy trình; **không tự che sự kiện hoặc xóa chứng cứ**.
2. Xác định phạm vi tính năng, luồng và phiên bản đã ảnh hưởng.
3. Đề xuất dừng/giới hạn tính năng hoặc xử lý khẩn cấp trong thẩm quyền.
4. Cung cấp nguồn sự thật Product về mục đích, phạm vi người nhận và cách dùng dự kiến.
5. Phối hợp sửa nguyên nhân trong backlog; bảo đảm test hồi quy và điều kiện bật lại.
6. Để đầu mối có thẩm quyền đánh giá nghĩa vụ thông báo sự cố và phản hồi bên liên quan theo luật.

### Khi cá nhân báo dữ liệu sai

Không chỉ trả “hệ thống đúng theo thuật toán”. PM cần xem **đường sửa sai, thời gian đồng bộ, ảnh hưởng của kết quả lỗi tới nơi nhận và cách giải thích trung thực**. Nếu API đã cập nhật nhưng BI/vendor còn bản cũ, không tuyên bố “đã sửa mọi nơi” trước khi có bằng chứng.

### Khi người dùng yêu cầu xóa

PM phải biết chức năng nào có thể xóa dữ liệu, chức năng nào tạo bản sao, và điều gì xảy ra khi một account bị đóng. Quyết định ngoại lệ theo luật cần đúng đầu mối; nhưng PM phải **xây đường thực thi và quan sát trạng thái**, không để chính sách chỉ tồn tại trên giấy.

## 24. Đo hiệu quả của PM về Privacy

Không nên đo bằng “số form Privacy đã được ký” hoặc “số người đồng ý chia sẻ”. Hãy đo **chất lượng quyết định, khả năng phòng ngừa và bằng chứng sản phẩm làm đúng**.

| Chỉ số/quan sát | Điều muốn biết | Giới hạn khi diễn giải |
|---|---|---|
| **Tính rõ ràng của purpose trong PRD** | Hoạt động mới có mục đích đủ cụ thể và Owner không? | Metadata có mặt không chứng minh căn cứ hợp pháp. |
| **Số yêu cầu giảm/bỏ dữ liệu trước build** | Có cân nhắc phương án ít xâm phạm không? | Không tối ưu “ít trường nhất” nếu làm hỏng chức năng hoặc an toàn thiết yếu. |
| **Phần trăm feature có data contract đã review** | Trường dữ liệu và người nhận có được kiểm soát? | Phải kiểm tra payload thật, không chỉ tài liệu. |
| **Lỗi phân quyền B2B/B2C tìm được trước release** | Phòng ngừa tiết lộ chéo tenant. | Số lỗi ít có thể do test ít, không hẳn an toàn hơn. |
| **Lệch giữa notice và luồng thực tế** | Minh bạch có đúng với sản phẩm không? | Một lỗi nghiêm trọng có thể quan trọng hơn nhiều lỗi nhỏ. |
| **Tỷ lệ retention và DSAR workflow đã kiểm thử** | Có thể thực hiện xóa/sửa/truy cập trong phạm vi không? | Job thành công chưa chắc mọi bản sao đã xử lý. |
| **Thời gian đóng các blocker rủi ro** | Product có ưu tiên vấn đề và Owner không? | Không làm giảm severity trên giấy để đạt KPI nhanh. |
| **Khả năng người dùng hiểu/lựa chọn** | Thông báo và cài đặt có hành động thực không? | Tỷ lệ click “Đồng ý” cao không chứng minh minh bạch tốt hơn. |
| **Review sau thay đổi vendor/AI/schema** | Hoạt động mới có được phát hiện sớm? | Đừng coi tất cả thay đổi có mức rủi ro ngang nhau. |

**KPI cũng có thể tạo tác hại** nếu khuyến khích đội PM giấu số lượng yêu cầu quyền hoặc tối ưu người dùng đồng ý nhiều nhất. Cần kết hợp đo lường với kiểm tra định tính, audit và phản hồi cá nhân.

## 25. Case study xuyên suốt: PM thiết kế lại lời nhắc học LearnHub

**Bối cảnh giả định:** LearnHub phục vụ học viên B2C và doanh nghiệp B2B. Một khách hàng yêu cầu “dashboard dự đoán nhân viên nào có nguy cơ không hoàn thành khóa, cập nhật hằng ngày, càng nhiều dữ liệu càng tốt”. Đây là yêu cầu có giá trị kinh doanh nhưng chứa **mục đích chưa rõ và nhiều khả năng gây tác động tới cá nhân**.

### Bước 1 — Tách bài toán kinh doanh khỏi giải pháp dữ liệu

**Bài toán:** giúp học viên hoàn tất khóa đúng hạn.  
**Không mặc định:** phải xây điểm AI cá nhân, theo dõi click liên tục hoặc cho HR xem toàn bộ hồ sơ.

PM đặt giả thuyết sản phẩm: “Lời nhắc theo hạn khóa + trạng thái hoàn thành có thể cải thiện kết quả mà dùng ít dữ liệu hơn.” Kiểm chứng giá trị bằng thử nghiệm có mục đích/điều kiện phù hợp trước khi mở rộng sang dự đoán phức tạp.

### Bước 2 — Tạo purpose–data–recipient matrix

| Mục đích | Dữ liệu cần đánh giá | Người nhận | Giới hạn PM đề xuất |
|---|---|---|---|
| Nhắc học viên trước hạn. | Mã tài khoản, khóa được phân công, hạn, trạng thái hoàn thành. | Học viên, dịch vụ thông báo. | Không cần GPS, ticket hoặc điểm AI. |
| Báo cáo tiến độ chương trình B2B. | Mã học viên theo chương trình, trạng thái hoàn thành theo quyền. | Quản trị viên chương trình được phân quyền. | Không bao gồm khóa tự mua và ticket. |
| Phân tích hiệu quả lời nhắc. | Sự kiện gửi/thành công và số liệu kết quả ở mức cần thiết. | Đội phân tích được phép. | Không tự tạo hồ sơ hành vi chi tiết. |
| Dự đoán nguy cơ bỏ học nếu cân nhắc sau. | Nguồn đặc trưng và kết quả cần đánh giá mới. | Chưa quyết định. | Chặn scope đến khi review AI/rủi ro/căn cứ. |

### Bước 3 — Cùng Engineering xem các đường xử lý

PM yêu cầu luồng: Learning Service quyết định ai đến hạn, Notification Service tạo bản tin tối thiểu, nhà cung cấp chỉ nhận trường để chuyển thư, báo cáo B2B giới hạn theo chương trình. Data team trình bày event schema, bản sao BI và lịch lưu giữ; PM không tự chọn retention number khi chưa có policy được phê duyệt.

### Bước 4 — Cùng UX/Privacy viết thông tin đúng lúc

Học viên nhận lời nhắc cần hiểu vì sao nhận: **khóa sắp đến hạn và hệ thống chưa ghi hoàn thành**. Thông báo rõ đây là hỗ trợ học tập, không phải kết luận về năng lực lao động. Người học có đường kiểm tra/sửa tiến độ sai; nội dung không lộ điểm nhạy cảm qua kênh chưa đủ an toàn.

### Bước 5 — Phân tách quyết định rủi ro

Khách hàng muốn nhận điểm AI để đưa vào đánh giá nhân viên. PM ghi **yêu cầu này ngoài scope** hiện tại, chuyển Privacy/Legal đánh giá mục đích, căn cứ, quan hệ lao động, người nhận và tác hại. Không thêm trường `dropout_risk_score` vào báo cáo chỉ vì đã có model nội bộ.

### Bước 6 — Viết acceptance tests và release gate

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| **LH-PM-01** | Người học đã hoàn tất bài, nhưng đồng bộ tới báo cáo chậm. | Quy tắc nhắc và xử lý lỗi không gửi/khẳng định sai không có kiểm soát. |
| **LH-PM-02** | Một tài khoản vừa có khóa cá nhân vừa có khóa B2B. | Chỉ khóa của chương trình được phép vào báo cáo doanh nghiệp. |
| **LH-PM-03** | Client sửa `tenant_id` trên API export. | Backend ngăn truy cập ngoài quyền. |
| **LH-PM-04** | Email vendor nhận event nhắc học. | Payload chỉ có trường trong allowlist. |
| **LH-PM-05** | SDK analytics phụ được bật. | Không thu/gửi trước khi điều kiện xử lý tương ứng được đáp ứng. |
| **LH-PM-06** | Người học sửa tiến độ sai. | Workflow cập nhật và theo dõi những bản sao/đầu ra phụ thuộc. |
| **LH-PM-07** | Dữ liệu nhắc học hết hạn lưu theo rule được phê duyệt. | Job xử lý và đối soát hoạt động đúng phạm vi. |
| **LH-PM-08** | Product yêu cầu thêm điểm AI vào báo cáo. | Có review scope và risk mới; không tự phát hành. |

### Bước 7 — Phát hành phiên bản ít rủi ro trước

PM có thể quyết định **chỉ ra mắt lời nhắc theo quy tắc minh bạch**, với những điều kiện cần thiết đã được phê duyệt và kiểm thử, thay vì chờ xây điểm AI có tác động rộng. Sau phát hành, theo dõi hiệu quả nhắc học, lỗi đồng bộ, phản hồi về riêng tư và các yêu cầu quyền để quyết định bước tiếp theo.

### Bước 8 — Thay đổi yêu cầu sau ba tháng

Giả sử đối tác đề nghị dùng dữ liệu lời nhắc để huấn luyện model marketing của họ. **Đây không còn là luồng dịch vụ ban đầu**. PM phải kích hoạt review về mục đích mới, căn cứ, bên nhận, hợp đồng, loại dữ liệu và tác động; không tự cho phép chỉ vì “data đã có”.

**Bài học từ case:** PM tạo giá trị không chỉ bằng cách đưa nhiều tính năng ra mắt nhanh, mà bằng cách **xác định đúng bài toán, chọn phạm vi hợp lý, ngăn dùng sai dữ liệu và giữ cho sản phẩm có khả năng giải thích, sửa và xóa khi cần**.

## 26. Khi PM và các bên có ưu tiên khác nhau

Trong thực tế có các xung đột cần giải quyết minh bạch.

| Tình huống | Phản ứng không phù hợp | Hướng PM nên thực hiện |
|---|---|---|
| Sales hứa “khách hàng xem được mọi dữ liệu”. | Đồng ý ngay và yêu cầu dev mở export. | Xác định phạm vi hợp đồng, căn cứ, người nhận, giới hạn B2B và đánh giá hậu quả. |
| Data muốn giữ raw events vĩnh viễn. | Đồng ý vì “phân tích sau rất hữu ích”. | Xác định mục đích hiện tại, phương án tổng hợp, retention và phương án tạo dữ liệu khi cần sau. |
| Legal/Privacy yêu cầu thêm review khi launch sát hạn. | Gắn nhãn rủi ro thấp rồi bỏ qua. | Làm rõ blocker/điều kiện, giảm scope, quyết định trong đúng thẩm quyền và để lại bằng chứng. |
| Engineering nói xóa dữ liệu trong backup rất khó. | Hứa “xóa ngay mọi nơi” với người dùng. | Đánh giá khả năng, quy tắc backup/restore và cách phản hồi thực tế theo luật/chính sách. |
| UX muốn chỉ một nút “Đồng ý tất cả”. | Chọn layout tối ưu chuyển đổi mà không xem mục đích. | Xem điều kiện, lựa chọn riêng khi cần, tính tự nguyện và kiểm thử hiểu. |
| Support thấy học viên báo điểm AI sai. | Trả lời “mô hình đã kiểm thử, chắc chắn đúng”. | Phối hợp kiểm tra dữ liệu gốc, độ bất định, tác động và đường sửa sai/xem xét. |
| Vendor nói dữ liệu “đã mã hóa nên không có privacy risk”. | Bỏ review mục đích và phạm vi. | Xem dữ liệu cần chuyển, quyền dùng lại, người nhận và retention ngoài bảo mật. |

### Phân biệt trade-off được phép và thiếu điều kiện bắt buộc

PM có thể quyết định **thứ tự ưu tiên của tính năng** và phương án ít dữ liệu hơn, nhưng không được “đánh đổi” nghĩa vụ pháp lý bắt buộc lấy thời gian ra mắt. Khi thiếu điều kiện xử lý, phương án đúng có thể là **không thu dữ liệu, không bật tính năng hoặc hoãn** cho tới khi đã đáp ứng.

## 27. Các anti-pattern của Product Manager

1. **“Privacy là việc của Legal.”** PM không mô tả mục đích/dữ liệu nên không ai có đầu vào để đánh giá.
2. **“Có consent rồi thì làm gì cũng được.”** Bỏ qua mục đích cụ thể, căn cứ phù hợp, tối thiểu hóa và quyền.
3. **“Thu trước, sẽ dùng sau.”** Tạo hồ sơ lớn không có nhu cầu đã được chứng minh.
4. **“Dữ liệu không có tên là ẩn danh.”** Bỏ qua mã bền vững, IP, cookie, dữ liệu suy luận và khả năng liên kết.
5. **“Frontend không hiện tức là không chia sẻ.”** API, export và event vẫn có thể trả dữ liệu thừa.
6. **“Mọi khách hàng B2B đều xem được tất cả vì họ trả tiền.”** Lẫn phạm vi mục đích, tenant và dữ liệu B2C.
7. **“Mô hình AI chính xác nên không có rủi ro.”** Không xem người nhận, tác động, nhóm chịu lỗi và giới hạn giải thích.
8. **“Vendor bảo mật tốt nên dùng dữ liệu gì cũng được.”** Bảo mật không thay căn cứ/mục đích/giới hạn dữ liệu.
9. **“DPIA/PIA đã hoàn tất, khỏi test.”** Biện pháp chưa triển khai hoặc luồng đã thay đổi.
10. **“Chỉ có một privacy review vào cuối dự án.”** Chặn quá muộn khi schema, SDK và đối tác đã được chốt.
11. **“Đã đóng ticket xóa nghĩa là đã xóa mọi nơi.”** Không có đối soát BI, cache, backup và nhà cung cấp.
12. **“Release trước rồi sửa notice sau.”** Thông tin và điều kiện có thể phải có trước hoạt động xử lý.
13. **“Giữ mọi thứ để có chứng cứ.”** Không phân loại mục đích, nhóm dữ liệu và thời hạn.
14. **“Tỷ lệ click Đồng ý cao là UX tốt.”** Dark patterns hoặc thông báo mơ hồ có thể nâng tỷ lệ mà giảm khả năng lựa chọn.
15. **“Không ai khiếu nại nên rủi ro thấp.”** Người dùng có thể không biết cách xử lý hoặc không tìm được kênh quyền.
16. **“Một Owner chung là đủ.”** Không biết ai chịu trách nhiệm với schema, thời hạn, luồng vendor và cách xử lý quyền.
17. **“Không có breach thì không có privacy harm.”** Tác hại vẫn có thể do giám sát quá mức, suy luận sai hoặc dùng đúng quyền kỹ thuật nhưng sai bối cảnh.
18. **“PM tự chấp thuận mọi rủi ro.”** Vượt thẩm quyền chuyên môn và quy trình quản trị.

## 28. Bài tập thực hành có lời giải

### Bài 1 — Ai phải làm gì khi thêm trường dữ liệu?

**Tình huống:** Sales đề nghị thêm `date_of_birth` vào form đăng ký học viên để “sau này cá nhân hóa”.

**Lời giải gợi ý:** PM hỏi mục đích và giá trị cụ thể, đánh giá có phương án ít dữ liệu hơn không và ghi field là ngoài scope nếu chưa cần. Privacy/Legal xem điều kiện xử lý khi thực sự đề xuất hoạt động; Engineering không tự thêm cột chỉ vì Sales yêu cầu. Nếu có mục đích đã phê duyệt, bổ sung UI/notice/retention và kiểm thử.

### Bài 2 — Privacy review đã duyệt nhưng API dư trường

**Tình huống:** Privacy chấp thuận tính năng tiếp tục học chỉ cần mã bài và trạng thái, nhưng response API trả cả email, điện thoại và ghi chú hỗ trợ.

**Lời giải gợi ý:** PM coi đây là chênh lệch giữa thiết kế và triển khai, tạo blocker/bug với test; Engineering sửa allowlist và backend authorization, Privacy đánh giá phạm vi nếu cần. Không tuyên bố đã hoàn tất chỉ vì có chữ ký review.

### Bài 3 — B2B muốn xem khóa học cá nhân

**Tình huống:** quản trị viên doanh nghiệp A yêu cầu xuất mọi khóa nhân viên từng học, kể cả khóa tự mua.

**Lời giải gợi ý:** PM không suy quyền từ việc khách hàng trả tiền; xem mục đích, quan hệ các bên, phạm vi chương trình, dữ liệu/luật áp dụng và quyền kỹ thuật. Đề xuất báo cáo giới hạn những trường và khóa cần thiết thuộc chương trình có quyền, chuyển cấp yêu cầu mở rộng cho Privacy/Legal.

### Bài 4 — Rút đồng ý nhưng SDK vẫn chạy

**Tình huống:** người dùng tắt lựa chọn analytics tùy chọn. UI lưu thành công nhưng SDK và event bus vẫn gửi identifier.

**Lời giải gợi ý:** PM phân loại đây là lỗi thực thi quan trọng; phối hợp Engineering/Privacy để dừng hoạt động phụ thuộc lựa chọn khi cần, kiểm tra queue/vendor và sửa test end-to-end. Không xem việc UI đổi trạng thái là bằng chứng đã tuân thủ.

### Bài 5 — PM có được quyết định “không cần DPIA”?

**Tình huống:** nhóm định xếp hạng nhân viên bằng điểm AI; PM cho rằng chỉ là dữ liệu tiến độ học nên không cần đánh giá tác động.

**Lời giải gợi ý:** PM phải cung cấp facts và sàng lọc rủi ro, chuyển đúng đầu mối Privacy/Legal/DPO khi có. Nghĩa vụ PIA/DPIA không thể chỉ suy ra từ tên dữ liệu hoặc ý kiến PM; cần xem mục đích, tác động, cách ra quyết định, người nhận và luật áp dụng.

### Bài 6 — Retention chưa được xác định

**Tình huống:** tính năng lưu điểm suy luận đã sẵn sàng, nhưng không ai xác định thời hạn; Data đề nghị giữ vô hạn để huấn luyện lại.

**Lời giải gợi ý:** PM yêu cầu Data Owner/Privacy/Legal xác định tiêu chí giữ và điều kiện xử lý, xem phương án giữ ít hơn/tổng hợp, làm rõ bản sao; đưa retention rule và test vào release gate. Không tự chốt thời hạn theo cảm tính hoặc cho chạy vì “sau này sẽ xóa”.

### Bài 7 — Khách hàng muốn kết quả “nhanh nhất”

**Tình huống:** doanh nghiệp muốn dashboard dự đoán ngay kỳ này, trong khi test cross-tenant chưa có.

**Lời giải gợi ý:** PM không bỏ điều kiện quan trọng. Có thể hoãn dashboard, ra mắt báo cáo tiến độ giới hạn và test đúng phạm vi, hoặc giảm dữ liệu/người nhận. Nếu rủi ro bắt buộc chưa được xử lý thì không phát hành hoạt động ấy.

### Bài 8 — Khiếu nại sau phát hành

**Tình huống:** người học nói công ty nhận điểm AI sai và từ chối cho họ tham gia khóa nâng cao.

**Lời giải gợi ý:** PM phối hợp đầu mối quyền riêng tư, Support, Data/AI và B2B để xác định dữ liệu, người nhận, mục đích và hậu quả; không tự kết luận mọi điểm đều đúng. Ưu tiên ngăn tác hại tiếp diễn trong thẩm quyền, sửa lỗi, cung cấp đường xem xét/quyền khi áp dụng, cập nhật risk register và test.

## 29. Checklist của PM trước khi đề xuất và phát hành

- [ ] **Mục đích:** đã viết rõ một hoặc nhiều purpose đáng tách, không chỉ “tối ưu trải nghiệm”?
- [ ] **Giá trị và phương án thay thế:** đã xem cách đạt mục tiêu bằng ít dữ liệu hoặc ít chia sẻ hơn?
- [ ] **Nhóm chủ thể:** đã phân biệt B2C/B2B, người lao động, trẻ em hoặc người thứ ba khi liên quan?
- [ ] **Loại dữ liệu:** biết nguồn trực tiếp/quan sát/bên khác/dẫn xuất, độ chi tiết và trường không cần?
- [ ] **Căn cứ và điều kiện luật:** đã được đầu mối có thẩm quyền xem xét, còn hạng mục nào chưa xác nhận?
- [ ] **Luồng xử lý:** data map có người nhận, SDK, event, BI, cache, export, AI, vendor và backup liên quan?
- [ ] **Quyền truy cập:** đã test record-level, tenant, program scope và không dùng client filter làm hàng rào duy nhất?
- [ ] **Privacy by Default:** trạng thái ban đầu có giới hạn xử lý/chia sẻ tùy chọn theo điều kiện áp dụng?
- [ ] **Minh bạch:** UX và notice mô tả đúng dữ liệu, mục đích, thời hạn, người nhận và quyền?
- [ ] **Lựa chọn:** hoạt động cần đồng ý có phân tách, ghi nhận và rút lại thực sự khi áp dụng?
- [ ] **Retention:** mỗi nhóm dữ liệu có trigger, thời hạn/tiêu chí, Owner, ngoại lệ và đường xóa/hạn chế?
- [ ] **Quyền cá nhân:** có kênh tiếp nhận, xác minh, tìm dữ liệu, sửa/xóa và phản hồi đúng trạng thái?
- [ ] **Vendor:** đã rà soát mục đích, payload, vai trò, nhà thầu phụ, điều kiện chuyển và hỗ trợ xóa/quyền?
- [ ] **AI/analytics:** đã xem dữ liệu suy luận, hạn chế ý nghĩa, sai lệch, người nhận và tác hại có thể có?
- [ ] **PIA/DPIA/risk:** đã làm sàng lọc, chuyển cấp và theo dõi biện pháp theo quy trình khi cần?
- [ ] **Acceptance criteria:** có test cụ thể cho trường dữ liệu, bên nhận, phân quyền, SDK và retention?
- [ ] **Release readiness:** các blocker bắt buộc đã được xử lý; quyết định có đúng thẩm quyền và bằng chứng?
- [ ] **Monitoring:** có cách nhận diện chênh lệch notice–system, lỗi xóa, cross-tenant và phản hồi người dùng?
- [ ] **Change management:** thêm field, model, mục đích, vendor hoặc người nhận có kích hoạt review lại?
- [ ] **Decommission:** có phương án kết thúc mục đích, gỡ tích hợp và xử lý bản sao khi ngừng tính năng?

## 30. Tóm tắt

**Trách nhiệm của Product Manager trong quyền riêng tư là làm cho sản phẩm không chỉ hữu ích mà còn có mục đích rõ, xử lý dữ liệu tương xứng, chia sẻ trong ranh giới hợp lệ, minh bạch, có khả năng thực hiện quyền và kiểm chứng được.** PM giữ vai trò nối nhu cầu kinh doanh với thiết kế, kỹ thuật, pháp lý, vận hành và tác động đối với cá nhân; **không tự trở thành DPO, controller hay người phê duyệt căn cứ pháp luật chỉ vì có quyền quyết định roadmap**.

Một PM làm tốt Privacy by Design có thể trả lời và chứng minh chuỗi câu hỏi: **Tại sao cần tính năng? → Cần dữ liệu nào? → Ai có thể nhận và sử dụng? → Mặc định ra sao? → Khi nào dữ liệu kết thúc vòng đời? → Người dùng hiểu/chọn/sửa/xóa thế nào? → Rủi ro còn lại là gì? → Bằng chứng nào xác nhận điều kiện phát hành?**

**Ghi nhớ:** Quyền riêng tư không phải một nhãn trên backlog, mà là **tập hợp những quyết định có người chịu trách nhiệm** đi từ discovery đến ngày ngừng tính năng. PM không cần tự làm mọi việc, nhưng phải chủ động đặt đúng câu hỏi, điều phối đúng chuyên môn, đưa yêu cầu vào sản phẩm và không coi công việc là hoàn tất khi hệ thống chưa chứng minh đang xử lý dữ liệu đúng phạm vi.
