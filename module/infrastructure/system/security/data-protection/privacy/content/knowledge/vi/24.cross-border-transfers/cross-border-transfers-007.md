# Điều khoản và biện pháp bảo vệ

**Chương:** Chuyển dữ liệu xuyên biên giới  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập đến thông báo minh bạch và quyền của chủ thể dữ liệu; thực hành Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

LearnHub vận hành nền tảng học tập ở Việt Nam, phục vụ cả người học cá nhân (B2C) và các chương trình đào tạo do doanh nghiệp phân công (B2B). Để gửi thông báo, đội Product muốn dùng một nhà cung cấp email có hạ tầng ở nước ngoài; để phân tích lỗi, đội Engineering cho phép chuyên gia hỗ trợ của vendor truy cập log từ một quốc gia khác; để cải thiện gợi ý khóa học, đội AI đề xuất gửi dữ liệu hành vi đến một dịch vụ mô hình quốc tế.

Trong cuộc họp, ba câu khẳng định xuất hiện: “Chúng ta đã ký NDA”, “Đã có TLS và mã hóa dữ liệu” và “Dữ liệu vẫn ở máy chủ Việt Nam, chỉ có nhân viên nước ngoài truy cập”. **Có phải các điều đó tự đủ để hợp pháp hóa và bảo vệ mọi luồng xử lý xuyên biên giới?** Không. Mỗi khẳng định có thể giải quyết **một phần** rủi ro nhưng bỏ ngỏ các câu hỏi pháp lý, người nhận, mục đích, quyền truy cập, chuyển tiếp và vòng đời dữ liệu.

Bài này tập trung vào **điều khoản và biện pháp bảo vệ (contractual and supplementary safeguards)** khi một hoạt động có yếu tố xử lý hoặc chuyển dữ liệu cá nhân xuyên biên giới. Trọng tâm không phải thuộc lòng tên mẫu hợp đồng, mà là biết **xác định luồng dữ liệu, chọn cơ chế phù hợp luật, ràng buộc đúng nghĩa vụ và chứng minh kiểm soát thực sự hiệu quả**.

> **Lưu ý pháp lý quan trọng:** “Chuyển dữ liệu xuyên biên giới”, “bên xuất/nhập dữ liệu”, “quốc gia thứ ba”, “adequacy”, “SCC”, “BCR”, “derogation”, “DPIA” và “đánh giá tác động chuyển dữ liệu” có nội hàm và điều kiện khác nhau tùy hệ thống luật, thời điểm, vai trò và hoạt động. Quy định ở Việt Nam, Liên minh châu Âu, Vương quốc Anh, các nước ASEAN và các khu vực khác có thể **không dùng cùng một cơ chế**. Không suy ra từ bài này rằng một mẫu SCC hoặc sự đồng ý luôn đủ cho dữ liệu chuyển từ Việt Nam; cũng không suy ra chỉ cần lập một hồ sơ nội bộ là đã đáp ứng mọi yêu cầu. Cần xác minh **quy định đang có hiệu lực**, thẩm quyền, hạn nộp/thông báo nếu áp dụng, phạm vi miễn trừ và hướng dẫn chính thức cho từng luồng trước khi triển khai. Mọi thời hạn, vai trò và tình huống LearnHub nêu trong bài đều là **minh họa**, không phải tư vấn pháp lý.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích sự khác nhau giữa **cơ chế chuyển dữ liệu theo pháp luật**, **điều khoản hợp đồng**, **biện pháp kỹ thuật/tổ chức** và **bằng chứng thực thi**.
2. Nhận diện luồng **gửi dữ liệu, lưu trữ tại nước ngoài, truy cập hỗ trợ từ xa, subprocessor, dữ liệu dẫn xuất, bản sao log/backup và chuyển tiếp** cần đánh giá theo luật liên quan.
3. Phân biệt chức năng và giới hạn của **quyết định công nhận mức bảo vệ tương đương (adequacy), điều khoản hợp đồng mẫu (SCC), quy tắc nội bộ ràng buộc (BCR), cơ chế theo luật sở tại và ngoại lệ/derogations**, khi những cơ chế ấy thực sự áp dụng.
4. Xây ma trận các điều khoản về **mục đích, chỉ dẫn, bên nhận, bảo mật, nhà thầu phụ, hỗ trợ quyền, sự cố, cơ quan nhà nước, lưu giữ, kiểm toán, ngừng hợp đồng và chuyển tiếp**.
5. Đánh giá hiệu lực biện pháp **mã hóa, quản lý khóa, giả danh hóa, phân quyền, giảm dữ liệu, giới hạn truy cập và giám sát**, không khẳng định chúng tự thay thế nghĩa vụ pháp luật.
6. Thiết kế bước **transfer risk/impact assessment** theo bối cảnh: luật/quyền tiếp cận, khả năng thực thi hợp đồng, dữ liệu và tác hại đối với cá nhân.
7. Tổ chức **transfer register**, versioned safeguards, Owner, approval, điều kiện phát hành, bằng chứng và trigger đánh giá lại.
8. Xử lý **vendor/subprocessor change, truy cập từ xa, sự cố, yêu cầu cung cấp của cơ quan nhà nước, thực hiện quyền cá nhân và offboarding**.
9. Phân tích tình huống LearnHub B2B/B2C, email service, AI provider và log hỗ trợ ở nước ngoài.
10. Kiểm thử những cam kết trên giấy bằng **API/SDK/network, IAM, dữ liệu bản sao, retention và quy trình sự cố**.

## 2. Ba lớp bảo vệ: không dùng một lớp thay cho lớp khác

Khi đánh giá chuyển dữ liệu xuyên biên giới, hãy dùng mô hình ba lớp:

| Lớp | Câu hỏi chính | Ví dụ | Điều **không** tự giải quyết |
|---|---|---|---|
| **1. Cơ chế pháp lý và điều kiện cho phép chuyển** | Luồng này chịu luật nào, có được chuyển theo cơ chế/điều kiện nào và có nghĩa vụ hồ sơ/thông báo/đánh giá riêng không? | Cơ chế công nhận mức bảo vệ, SCC/BCR theo khung luật áp dụng, quy định chuyển dữ liệu của quốc gia liên quan. | Không tự ngăn SDK thu thừa hoặc người nhận dùng ngoài mục đích. |
| **2. Điều khoản hợp đồng và quản trị** | Các bên có quyền/nghĩa vụ gì với mục đích, dữ liệu, subprocessor, truy cập, sự cố, quyền và xóa? | Thỏa thuận xử lý dữ liệu, điều khoản chuyển, nghĩa vụ audit và hỗ trợ thực hiện quyền. | Một chữ ký không chứng minh thực tế data flow đang tuân thủ. |
| **3. Biện pháp kỹ thuật/tổ chức vận hành** | Dữ liệu được giảm, mã hóa, phân quyền, giới hạn bên nhận, lưu và xóa như thế nào? | Field allowlist, encryption, key management, JIT, tenant isolation, kiểm soát export, retention. | Mã hóa không tự là cơ sở hợp pháp cho một luồng bị cấm hay chưa đáp ứng điều kiện. |

**Bằng chứng kiểm chứng** là sợi chỉ nối cả ba lớp: hợp đồng phiên bản nào đang áp dụng, cấu hình nào đang chạy, dữ liệu nào thực được gửi, ai có thể truy cập và khi nào quyền bị thu hồi.

### Một ví dụ phản chứng

LearnHub ký điều khoản bảo mật và bật TLS đến API của AI vendor, nhưng gửi toàn bộ nội dung ticket Support chứa thông tin nhạy cảm để huấn luyện mô hình ngoài mục đích hỗ trợ. **TLS và NDA không trả lời** liệu hoạt động huấn luyện có căn cứ/điều kiện phù hợp, có đúng người nhận/mục đích, có giảm dữ liệu hay đã thông báo và tôn trọng quyền cá nhân.

## 3. “Chuyển dữ liệu xuyên biên giới” không chỉ là đặt server ở nước ngoài

Về thực hành, cần nhận diện những **đường dữ liệu có yếu tố nước ngoài**; sau đó chuyên môn pháp lý xác định đường nào cấu thành “transfer” theo **luật áp dụng**. Tránh tự gộp mọi trường hợp thành một kết luận duy nhất.

| Luồng thực tế | Câu hỏi kỹ thuật cần xác minh | Câu hỏi pháp lý phải đánh giá |
|---|---|---|
| Backend Việt Nam gửi email người học sang API nước ngoài. | Payload, điểm đến, retry/log và vendor chain? | Có thuộc định nghĩa chuyển dữ liệu; cơ chế và nghĩa vụ nào? |
| Dữ liệu lưu trong vùng Việt Nam, chuyên gia vendor ở nước khác xem log. | Có remote access? Trường nào được nhìn/chép/lưu? | Remote access có bị coi là transfer hoặc xử lý chịu điều kiện gì? |
| Nhà cung cấp lưu chính trong nước nhưng backup ở nơi khác. | Vùng backup, TTL, encryption và restore? | Chuyển lưu bản sao có nghĩa vụ gì? |
| SDK trình duyệt của người học gửi event trực tiếp ra vendor. | DNS/endpoint, device ID, IP, event và trạng thái lựa chọn? | Ai là bên gửi/nhận, có xử lý/transfer nào cần điều kiện? |
| Processor A thuê subprocessor B ở quốc gia khác. | Dữ liệu nào tới B, ai có quyền, có chuyển tiếp thêm? | Điều khoản và yêu cầu onward transfer/subprocessor? |
| Dashboard B2B có quản trị viên ở nước ngoài. | Dữ liệu B2B nào được cung cấp; admin thuộc tenant nào? | Vai trò bên nhận, mục đích và điều kiện chuyển liên quan? |
| Công ty nước ngoài cung cấp key management nhưng không nhận bản rõ. | Ai giữ khóa, ai có thể giải mã, metadata nào được chuyển? | Vai trò và dữ liệu thực được xử lý; có transfer theo luật? |

**Không phán quyết chỉ bằng sơ đồ mạng.** Một đường TLS kết thúc ở nước ngoài chưa nói đủ về chuỗi bên nhận; một server trong nước cũng chưa nói đủ về quyền nhân viên nước ngoài.

## 4. Xác định luật áp dụng, vai trò và từng hoạt động xử lý

Luồng cross-border cần bắt đầu bằng **facts**, không bắt đầu bằng việc chọn mẫu hợp đồng phổ biến trên Internet.

### Fact sheet cần có

- Tổ chức nào xử lý và vì mục đích nào; **controller/processor** hoặc vai trò tương ứng theo từng luật.
- Chủ thể dữ liệu thuộc nhóm nào: B2C, B2B, người lao động, trẻ em nếu có, đối tượng khác.
- Dữ liệu nào: ID, email, lịch sử khóa, điểm thi, ticket, log, trường nhạy cảm, điểm AI và bản dẫn xuất.
- Nguồn thu, mục đích ban đầu, căn cứ/điều kiện xử lý và thay đổi mục đích dự kiến.
- Nước/địa điểm của **bên gửi, bên nhận, điểm xử lý, lưu trữ, hỗ trợ, backup và nhà thầu phụ**.
- Ai quyết định mục đích, ai có chỉ dẫn, ai có thể tái sử dụng dữ liệu và ai chịu trách nhiệm xử lý quyền/sự cố.
- Thời hạn và bản sao trong hệ thống gửi, hệ thống nhận, log, queue, cache, backup, AI outputs.
- Các điều kiện pháp lý đang có hiệu lực liên quan tới nguồn, người nhận, đối tượng, loại dữ liệu và chuyển tiếp.

### Phân biệt nhiệm vụ pháp lý và nhiệm vụ kỹ thuật

Data/Engineering cung cấp **bằng chứng luồng và cấu hình**; Privacy/Legal hoặc đầu mối được giao xác định **cơ chế/điều kiện**; Product/Data Owner đánh giá **tính cần thiết và mục đích**; Security chứng minh **biện pháp bảo vệ**. Không để một team kết luận thay chuyên môn chỉ vì người đó nắm API.

## 5. Cơ chế chuyển theo pháp luật: nhìn đúng phạm vi áp dụng

Các tên dưới đây thường gặp khi nghiên cứu một số hệ thống bảo vệ dữ liệu, đặc biệt trong bối cảnh châu Âu. Chúng **không tạo một “menu áp dụng toàn thế giới”**.

| Cơ chế/khái niệm | Chức năng ở những hệ thống luật có quy định | Cần kiểm tra trước khi dùng |
|---|---|---|
| **Adequacy / công nhận bảo vệ tương đương** | Cơ chế công nhận một điểm đến hoặc khuôn khổ cụ thể bảo đảm mức bảo vệ theo điều kiện của hệ thống luật đó. | Quyết định **còn hiệu lực**, phạm vi tổ chức/loại dữ liệu, ngoại lệ và dòng chuyển thực tế có đáp ứng không? |
| **Standard Contractual Clauses (SCCs)** | Điều khoản hợp đồng mẫu do cơ quan có thẩm quyền ban hành trong một số chế độ; ràng buộc các bên theo module/vai trò/hoạt động. | Đúng phiên bản/module, các bên, annex, transfer assessment, luật địa phương và biện pháp bổ sung nếu cần? |
| **Binding Corporate Rules (BCRs)** | Cơ chế áp dụng cho những cấu trúc/nhóm tổ chức đáp ứng quy trình và điều kiện được phê duyệt theo chế độ tương ứng. | Đúng pháp nhân, hoạt động, phạm vi được phê duyệt và nghĩa vụ giám sát? |
| **Các cơ chế pháp luật/điều ước/khuôn khổ khác** | Có thể cho phép chuyển theo những điều kiện cụ thể, tùy quốc gia và loại hoạt động. | Có thực sự được luật nguồn công nhận, điều kiện và đối tượng nào? |
| **Derogations / ngoại lệ cụ thể** | Những trường hợp luật quy định cho một số luồng nhất định khi đáp ứng điều kiện riêng. | Có phù hợp tính chất ngoại lệ, thông tin, tính cần thiết và giới hạn áp dụng không? |
| **Đồng ý** | Có thể có vai trò trong một số điều kiện theo luật hoặc mục đích; không phải cơ chế phổ quát. | Có tự nguyện, cụ thể, đủ thông tin, có hiệu lực và đáp ứng **đúng quy định về transfer** không? |
| **Hồ sơ/đánh giá/đăng ký chuyển dữ liệu** | Một số chế độ có nghĩa vụ tài liệu, đánh giá, nộp hoặc thông báo cơ quan có thẩm quyền. | Quy định hiện hành nào, ai phải thực hiện, lúc nào, nội dung/bằng chứng và ngoại lệ gì? |

### Ba giới hạn phải ghi nhớ

1. **SCC không tự thay GDPR/luật khác:** cần các điều kiện xử lý chung và nghĩa vụ chuyển dữ liệu khác theo khung luật thích hợp.
2. **Có hợp đồng không đồng nghĩa pháp luật bắt buộc công nhận hợp đồng đó làm cơ chế chuyển:** cần kiểm tra khung nguồn và các bên.
3. **Một ngoại lệ không phải giải pháp mặc định cho chuỗi truyền lặp lại** nếu luật hạn chế tính chất/tần suất/phạm vi của ngoại lệ đó.

Không chép module SCC từ luồng controller–processor sang processor–processor mà không xem vai trò. Không tự khẳng định một quốc gia “đã được công nhận adequacy” vào ngày phát hành nếu chưa kiểm tra nguồn chính thức mới nhất.

## 6. Chọn cơ chế: một cây quyết định có điều kiện

~~~mermaid
flowchart TD
    A["Luồng có yếu tố nước ngoài"] --> B["Xác định facts: nguồn, đích, actor, recipient, data, purpose"]
    B --> C{"Theo luật áp dụng có phải transfer chịu điều kiện?"}
    C -->|"Chưa xác định"| D["Privacy/Legal xác minh; không suy đoán"]
    C -->|"Không theo điều kiện xét"| E["Vẫn kiểm soát bảo mật, mục đích, recipient và privacy"]
    C -->|"Có"| F{"Có cơ chế/điều kiện áp dụng còn hiệu lực?"}
    F -->|"Chưa có hoặc chưa đủ"| G["Không tự bật luồng; tìm cơ chế phù hợp hoặc đổi thiết kế"]
    F -->|"Có"| H["Kiểm tra scope, vai trò, dữ liệu, lawful processing và transfer requirements"]
    H --> I["Assess rủi ro luật nơi nhận và hiệu lực safeguards khi cần"]
    I --> J["Điều khoản + biện pháp kỹ thuật/tổ chức + quyền + onward transfer"]
    J --> K{"Chứng cứ và yêu cầu bắt buộc đạt?"}
    K -->|"Không"| G
    K -->|"Có"| L["Approve scoped version, triển khai có kiểm soát"]
    L --> M["Verify runtime, monitor drift và reevaluate"]
~~~

**Đây là cây quyết định về quy trình, không phải phần mềm tự kết luận pháp lý.** “Có luật áp dụng” và “có cơ chế hợp lệ” là câu hỏi chuyên môn, không được trả lời chỉ từ hostname, IP hoặc một checkbox.

## 7. Adequacy: phạm vi quan trọng hơn tên quốc gia

Trong khung luật có quy định **công nhận mức bảo vệ tương đương**, một quyết định phù hợp có thể ảnh hưởng cơ chế chuyển. Tuy nhiên phải xem:

- Cơ quan nào ban hành và **văn bản cụ thể còn hiệu lực**.
- Có áp dụng cho **mọi tổ chức** ở điểm đến hay chỉ một **ngành, loại bên nhận hoặc khuôn khổ** nhất định.
- Có **ngoại lệ** về loại dữ liệu, mục đích hay hoạt động xử lý.
- Có thay đổi/đình chỉ/hạn chế theo thời điểm và điều kiện pháp luật không.
- Luồng có **onward transfers** tới nơi không nằm trong phạm vi được công nhận không.
- Nghĩa vụ thông báo, mục đích, minimization, quyền và retention vẫn phải thực hiện như thế nào.

**Adequacy không có nghĩa “được dùng dữ liệu cho mọi mục đích”.** Nó chỉ giải quyết khía cạnh được luật xác định, không loại bỏ nghĩa vụ xử lý chung hoặc kiểm soát thực thi ở vendor.

## 8. SCC: điều khoản hợp đồng mẫu không phải một tệp đính kèm trang trí

Trong những chế độ cho phép dùng **Standard Contractual Clauses**, SCC có thể là công cụ ràng buộc bên gửi/bên nhận theo những nghĩa vụ bảo vệ. Điều khoản mẫu cần được dùng **đúng cơ chế, module và phạm vi**.

### Cấu phần cần đối chiếu

| Thành phần | Câu hỏi thực hành |
|---|---|
| **Parties** | Đúng pháp nhân và vai trò của bên xuất/nhập dữ liệu trong hoạt động này? |
| **Module/relationship** | Controller→controller, controller→processor, processor→processor hoặc quan hệ nào đang thực tế phát sinh? |
| **Description of transfer** | Dữ liệu, chủ thể, mục đích, tần suất, recipient, nơi và thời hạn rõ chưa? |
| **Technical & organizational measures** | Phụ lục mô tả biện pháp cụ thể, có thể kiểm chứng và còn đúng thực tế? |
| **Subprocessor/onward transfers** | Quyền/điều kiện cho bên nhận tiếp theo, cơ chế thông báo, kiểm soát hợp đồng? |
| **Data subject rights** | Khi cá nhân yêu cầu thông tin/sửa/xóa, hai bên phối hợp và trả lời ra sao? |
| **Government requests** | Bên nhận xử lý yêu cầu cơ quan nhà nước theo quy trình nào trong giới hạn luật? |
| **Breach/security incidents** | Thông báo, phối hợp, bằng chứng và điều tra theo cam kết/luật? |
| **Audit/evidence** | Bên gửi kiểm tra điều kiện/tuân thủ thế nào, ai có quyền audit? |
| **Termination/suspension** | Khi điều kiện không còn được đáp ứng, dừng luồng và xử lý dữ liệu ra sao? |

**Không tự sửa điều khoản mẫu làm suy yếu nội dung bắt buộc trong một cơ chế quy định cách dùng mẫu.** Phần mô tả, phụ lục và các bổ sung được phép phải được người có thẩm quyền rà soát, không biến thành những hứa hẹn chung như “uses industry-standard encryption”.

### Một sai lầm thường gặp

Vendor ký SCC nhưng phụ lục chỉ ghi “data: all customer content”, “purpose: provide services”, “subprocessors: as updated” mà **không có bản đồ thực tế, loại dữ liệu và cam kết vận hành đủ rõ**. Có thể còn thiếu facts hoặc điều kiện; không thể chứng minh scope phù hợp chỉ từ dòng chữ “SCC signed”.

## 9. BCR và cơ chế nội bộ trong nhóm công ty

**Binding Corporate Rules** trong những chế độ áp dụng có thể thiết lập nghĩa vụ ràng buộc trong một nhóm doanh nghiệp theo phạm vi/điều kiện được thẩm định hoặc phê duyệt. Tuy nhiên:

- Không phải mọi nội quy nội bộ có tên “global privacy policy” đều là BCR hợp lệ.
- Không phải mọi công ty trong nhóm hay mọi loại dữ liệu đều được mặc nhiên bao phủ.
- Cần xác minh **pháp nhân, luồng, phạm vi phê duyệt, nghĩa vụ, cơ chế thực thi và giám sát**.
- Khi nhóm có nhà cung cấp bên ngoài, **onward transfer** có thể cần cơ chế khác.
- Kiểm soát kỹ thuật và mục đích xử lý không được nới rộng chỉ vì có quy tắc nhóm.

### Ví dụ LearnHub

Nếu LearnHub có công ty liên kết xử lý một phần báo cáo đào tạo ở nước khác, không thể chỉ nói “hai đơn vị cùng tập đoàn nên không cần đánh giá”. Cần xác định **vai trò các đơn vị, dữ liệu được chuyển, cơ chế luật cho luồng này và các ràng buộc thực sự áp dụng**.

## 10. Derogations và sự đồng ý: không dùng làm “đường tắt” thường trực

Một số chế độ luật cho phép **ngoại lệ có điều kiện** đối với một số tình huống chuyển. Nếu dựa vào ngoại lệ, cần phân tích chính xác:

1. Cơ chế đó có **tồn tại trong luật nguồn đang áp dụng** không?
2. Tình huống có đáp ứng **mục đích và điều kiện cụ thể** của ngoại lệ không?
3. Luồng có **lặp lại/quy mô lớn** khiến ngoại lệ không phù hợp theo luật tương ứng không?
4. Chủ thể có thực sự được cung cấp thông tin và lựa chọn cần thiết nếu dựa trên đồng ý không?
5. Có quan hệ quyền lực hoặc áp lực (ví dụ người lao động) ảnh hưởng tính tự nguyện của đồng ý không?
6. Có phương án ít dữ liệu hoặc điểm xử lý khác thay thế không?
7. Việc rút đồng ý, quyền và downstream ảnh hưởng hoạt động ra sao?
8. Có nghĩa vụ đánh giá, ghi nhận hoặc thông báo khác vẫn phải thực hiện không?

**Không gắn checkbox “Tôi đồng ý dữ liệu chuyển ra nước ngoài” rồi bỏ qua toàn bộ cơ chế chuyển, mục đích, bản sao và quyền cá nhân.** Mức độ đầy đủ của đồng ý/ngoại lệ phải theo luật thực tế, không do Product tự quyết.

## 11. Transfer impact assessment: xem hiệu lực biện pháp tại nơi nhận

Khi một cơ chế/khung pháp luật hoặc đánh giá rủi ro cần xem **môi trường pháp lý và thực tiễn ở nơi nhận**, chỉ ký hợp đồng có thể chưa đủ. Một quy trình thường gọi **Transfer Impact Assessment (TIA)** trong một số bối cảnh giúp đánh giá **luồng cụ thể**, không chỉ chấm điểm cả quốc gia.

### Các nhóm facts cần nghiên cứu

| Nhóm | Câu hỏi | Bằng chứng có thể dùng |
|---|---|---|
| **Bên nhận và dịch vụ** | Bên nhận là ai, hoạt động thực tế và người có thể truy cập? | Contract, vendor facts, organizational/technical diagram. |
| **Dữ liệu và mục đích** | Trường, độ nhạy, số lượng, tần suất, khả năng định danh? | Data inventory, schema, DPIA khi liên quan. |
| **Luật nơi nhận** | Có yêu cầu tiếp cận/công bố dữ liệu hoặc giới hạn quyền gì liên quan? | Nguồn pháp lý đáng tin và tư vấn chuyên môn mới nhất. |
| **Thực tiễn** | Biện pháp hợp đồng có khả thi; vendor từng gặp yêu cầu gì trong phạm vi có thể xác minh? | Báo cáo minh bạch, tư liệu vendor, kiểm chứng thích hợp. |
| **Biện pháp kỹ thuật** | Ai giữ khóa, ai có thể giải mã, có mã hóa trước khi rời nguồn không? | Architecture, key policy, kiểm thử. |
| **Biện pháp tổ chức/hợp đồng** | Có challenge process, hạn chế government request và onward transfer? | Điều khoản, policy, audit. |
| **Tác hại đối với cá nhân** | Lộ dữ liệu có thể gây mất an toàn, danh dự, tài chính, cơ hội không? | Privacy risk assessment có tham vấn các nhóm. |
| **Dữ liệu còn lại** | Log, backup, cache, SDK, AI outputs và subprocessor có trong đánh giá? | Vendor register, data flow, rights/retention test. |
| **Kết luận có điều kiện** | Có thể tiếp tục, phải bổ sung kiểm soát hay phải dừng/đổi kiến trúc? | Signed decision và evidence, hạn xem lại. |

### Kết luận phải thực chất

Một báo cáo chỉ ghi “rủi ro quốc gia thấp” không chứng minh hiệu lực safeguards của luồng **gửi dữ liệu nhạy cảm dạng bản rõ tới dịch vụ phân tích**. Ngược lại, một dịch vụ chỉ nhận kết quả tổng hợp đã được xác định là không còn dữ liệu cá nhân trong bối cảnh cụ thể có thể dẫn đến phạm vi đánh giá khác. Không kết luận bằng khẩu hiệu hoặc một điểm số rủi ro duy nhất.

## 12. Tác hại quyền riêng tư và tính cần thiết của dữ liệu chuyển

Khi một dữ liệu đã đủ phục vụ mục đích **trong nước**, gửi thêm sang bên nhận nước ngoài chỉ vì “đang có API” có thể làm tăng bề mặt rủi ro không cần thiết.

| Loại dữ liệu | Nhu cầu có thể có | Tác hại khi chuyển/thể hiện sai phạm vi |
|---|---|---|
| Email để gửi thông báo. | Đến đúng người nhận qua dịch vụ email được đánh giá. | Lộ liên hệ, spam, profiling, mất quyền kiểm soát recipient. |
| Tiến độ khóa B2B. | Báo cáo chương trình được phân công. | Doanh nghiệp biết lịch sử học cá nhân không liên quan. |
| Điểm/câu trả lời thi. | Chấm và phản hồi theo quyền. | Gán nhãn năng lực, mất cơ hội hoặc lộ thông tin nhạy cảm. |
| Ticket hỗ trợ. | Giải quyết vụ việc cụ thể. | Tiết lộ đời tư, thông tin người thứ ba, suy luận sức khỏe. |
| Log IP, device ID. | Bảo vệ tài khoản theo mục đích. | Theo dõi hành vi, liên kết nguồn, tái định danh. |
| Điểm AI nguy cơ bỏ khóa. | Hỗ trợ học phù hợp nếu được đánh giá. | Nhầm dự đoán với sự thật, đánh giá nhân sự không đúng. |
| Chứng từ thanh toán. | Đối soát/giao dịch theo nhu cầu. | Gian lận và lộ giao dịch tài chính. |
| Khóa/cấu hình bí mật. | Không nên chuyển trong dữ liệu nghiệp vụ. | Có thể mở rộng khả năng truy cập trái phép hệ thống. |

**Bước giảm rủi ro hiệu quả nhất đôi khi là không chuyển trường đó.** Hãy hỏi liệu có thể gửi **trạng thái, mã tham chiếu, kết quả tổng hợp, số liệu thống kê hoặc dữ liệu giảm định danh** thay vì nguyên hồ sơ.

## 13. Điều khoản cốt lõi số 1: mục đích, phạm vi và chỉ dẫn xử lý

Hợp đồng bảo vệ dữ liệu không nên chỉ nói “sử dụng dữ liệu để cung cấp dịch vụ” nếu dịch vụ có nhiều chức năng và người nhận khác nhau. Cần mô tả rõ:

- **Mục đích:** gửi thư dịch vụ, hosting, xử lý yêu cầu hỗ trợ hay một hoạt động khác.
- **Nhóm chủ thể:** người học cá nhân, học viên B2B, nhân viên, người được mời hoặc nhóm khác.
- **Loại dữ liệu:** trường thực cần, dữ liệu đặc biệt/nhạy cảm nếu có, dữ liệu suy luận.
- **Hoạt động được phép:** lưu, nhận, gửi, xử lý, hỗ trợ, phát hiện lỗi; quyền dùng cho AI/marketing phải đánh giá riêng.
- **Giới hạn mục đích riêng của recipient:** có được phân tích/chia sẻ/tái dùng để phát triển sản phẩm hoặc training model không?
- **Chỉ dẫn hợp lệ và quy trình thay đổi:** ai được ban hành chỉ dẫn, bằng chứng, phản hồi khi chỉ dẫn có xung đột.
- **Trường hợp phát hiện xử lý không phù hợp:** kênh báo, dừng, làm rõ và phối hợp.

### Minh họa scope chính xác hơn

Thay vì: “Provider xử lý dữ liệu khách hàng để cung cấp dịch vụ.”

Hãy mô tả về mặt nghiệp vụ: “Provider nhận email đích và mã mẫu thông báo để phân phối thông tin dịch vụ do LearnHub yêu cầu; không nhận lịch sử khóa B2C, ticket hỗ trợ, câu trả lời bài thi hoặc điểm AI cho chức năng này; mọi tính năng theo dõi hành vi hoặc dùng dữ liệu cho mục đích độc lập cần đánh giá riêng”.

Đây là **mô tả để soạn hợp đồng/data contract**, không phải điều khoản pháp lý hoàn chỉnh. Các bên phải điều chỉnh ngôn ngữ theo luật/hợp đồng thực tế và cơ chế chuyển đã chọn.

## 14. Điều khoản cốt lõi số 2: bên nhận, subprocessor và onward transfers

Một luồng ban đầu có thể đến Vendor A rồi được xử lý tiếp bởi nhà cung cấp hosting, log, support hoặc AI tại những nơi khác. **Onward transfer** là ranh giới cần kiểm soát, không được lược bỏ trong sơ đồ vì “LearnHub chỉ ký với A”.

### Điều khoản/quy trình cần xem

| Nội dung | Câu hỏi thực hành |
|---|---|
| **Recipient list** | Có biết pháp nhân hoặc nhóm bên nhận và hoạt động của họ không? |
| **Subprocessor engagement** | Cơ chế chấp thuận/thông báo/phản đối theo hợp đồng và luật là gì? |
| **Onward transfer conditions** | Bên nhận có quyền chuyển tiếp gì và bảo đảm tương ứng nào? |
| **Purpose limits** | Bên phụ có được dùng dữ liệu ngoài mục đích ban đầu không? |
| **Security baseline** | Kiểm soát kỹ thuật/tổ chức có được áp dụng xuyên chuỗi không? |
| **Rights/deletion** | Khi sửa/xóa/hạn chế, các bên phụ phải phối hợp ra sao? |
| **Incident cooperation** | Ai thông báo cho ai và cung cấp bằng chứng gì? |
| **Change notification** | Làm sao phát hiện thêm recipient/region/bên phụ trước khi xử lý mới? |
| **Accountability** | Ai chịu trách nhiệm theo pháp luật/hợp đồng nếu bên phụ không tuân thủ? |

**Subprocessor có thể ở cùng quốc gia hoặc ở nước khác**; không mặc định mọi thay đổi subprocessor đều là chuyển xuyên biên giới. Nhưng nếu data flow mới có yếu tố nước ngoài, cần đánh giá lại theo luật và cơ chế thực tế.

## 15. Điều khoản cốt lõi số 3: bảo mật và quyền truy cập của bên nhận

“Bảo mật hợp lý” thường quá chung chung để biến thành tiêu chí kiểm thử. Cần mô tả **trách nhiệm và các biện pháp có thể kiểm chứng** tương ứng rủi ro, không nhất thiết công bố bí mật kỹ thuật.

### Nội dung thường cần làm rõ

1. Xác thực nhân viên/service account và **nguyên tắc quyền tối thiểu**.
2. Quyền truy cập theo **nhiệm vụ, thời gian, record và mức nhạy cảm**, không dùng shared account nếu không có cơ chế kiểm soát tương ứng.
3. Mã hóa dữ liệu khi truyền/lưu, cùng **quyền quản lý khóa và quy trình giải mã**.
4. Giới hạn **file export, snapshot, cache, log, bản sao và xử lý trong môi trường test**.
5. Phân tách dữ liệu **theo tenant/khách hàng và mục đích**, có kiểm thử cách ly.
6. Phát hiện truy cập bất thường, phản ứng sự cố và duy trì log ở mức cần thiết.
7. Đánh giá lỗ hổng, kiểm soát thay đổi, audit và kiểm tra bên phụ.
8. Cơ chế thu hồi quyền khi nhân sự/vendor thay đổi hoặc kết thúc hợp đồng.
9. Bảo vệ bí mật kỹ thuật/credential, kể cả trong trao đổi hỗ trợ.
10. Kiểm thử định kỳ điều khoản có còn khớp cấu hình đang chạy không.

**Một chứng nhận an toàn hoặc tuyên bố “industry standard” là bằng chứng hỗ trợ, không thay mô tả luồng, người nhận, mục đích, quyền chủ thể và tình trạng triển khai.**

## 16. Điều khoản cốt lõi số 4: sự cố, thông báo và phối hợp điều tra

Một bên nhận ở nước ngoài có thể phát hiện truy cập bất thường, gửi nhầm file, lộ API key hoặc lỗi cấu hình public bucket. Những tình huống này cần **kênh phối hợp có trách nhiệm** giữa các tổ chức, không chỉ lời hứa “bảo mật dữ liệu”.

### Những nội dung nên xác định

| Hạng mục | Cần làm rõ | Vì sao quan trọng? |
|---|---|---|
| **Định nghĩa và phân loại sự kiện** | Security incident, personal data breach, data misuse, truy cập ngoài chỉ dẫn được xử lý thế nào? | Không phải mọi sự kiện trùng một định nghĩa pháp lý, nhưng vẫn cần ứng phó. |
| **Thời điểm thông báo** | Khi phát hiện hoặc nghi ngờ, bên nhận phải thông tin cho ai và theo điều kiện/hạn nào? | Để bên chịu trách nhiệm đủ dữ liệu đánh giá nghĩa vụ và cô lập. |
| **Đầu mối 24/7 khi cần** | Người nhận, kênh dự phòng, thẩm quyền ra quyết định. | Tránh email tới nhân viên đã nghỉ hoặc hộp thư không ai quản. |
| **Nội dung thông báo** | Hệ thống, loại dữ liệu, chủ thể, recipient, khoảng thời gian, biện pháp đã làm, độ chắc chắn. | Tạo đánh giá trung thực, không hứa mọi sự kiện đều có đầy đủ facts ban đầu. |
| **Containment** | Có thể ngừng API, thu hồi link/token, chặn export hoặc khoanh phạm vi không? | Ngăn tiếp tục lộ dữ liệu. |
| **Forensics/evidence** | Bằng chứng được giữ, tiếp cận và chia sẻ ra sao, tránh lộ thêm PII? | Không biến điều tra thành một disclosure mới. |
| **Thông báo bên bị ảnh hưởng/cơ quan** | Ai quyết định nghĩa vụ và nội dung theo luật liên quan? | Không nhầm thông báo từ vendor cho khách hàng với thông báo pháp lý cho cá nhân. |
| **Khắc phục và hậu kiểm** | Root cause, regression test, quyền, data flow và kiểm soát mới. | Ngăn lặp lại và theo dõi bản sao còn tồn tại. |

**Không có một hạn thông báo chung cho mọi loại sự cố và mọi khu vực.** Hạn, người phải thông báo, ngưỡng và nội dung phụ thuộc chế độ luật/hợp đồng; cần được xác minh trước khi viết vào quy trình.

### Điều kiện không thể chỉ để ở hợp đồng

Khi incident xảy ra, vendor có thể không truy xuất được log gắn mã request hoặc không biết subprocessor đã giữ bản sao nào. Vì vậy hãy **diễn tập**, xác minh capability và kênh liên hệ, không chỉ hỏi “có cam kết hỗ trợ hay không”.

## 17. Điều khoản cốt lõi số 5: yêu cầu quyền của chủ thể dữ liệu

Chuyển dữ liệu ra nước ngoài không được biến quyền riêng tư của cá nhân thành một “hộp đen”. Các quyền có thể gồm thông tin, truy cập, sửa, xóa, hạn chế, phản đối, rút sự đồng ý hoặc quyền khác **tùy luật áp dụng**.

### Các nghĩa vụ hỗ trợ cần mô tả

1. **Data discovery:** bên gửi và nhận xác định dữ liệu một cá nhân nằm ở đâu, gồm log, cache, backup, dữ liệu dẫn xuất.
2. **Identity and authority:** ai xác minh yêu cầu, mức xác minh tương xứng, không thu thêm giấy tờ mặc định.
3. **Access/copy:** nếu được và phải cung cấp, định dạng/kênh bảo vệ và xử lý dữ liệu người thứ ba thế nào.
4. **Rectification:** dữ liệu sai ở nguồn được cập nhật đến hệ thống nhận, báo cáo và suy luận liên quan ra sao khi cần.
5. **Deletion/restriction:** ai xóa/hạn chế ở nguồn, bản sao và bên phụ; ngoại lệ giữ hợp lệ được quản lý thế nào.
6. **Consent/choice state:** những luồng thực sự dựa trên đồng ý hoặc lựa chọn liên quan có dừng/điều chỉnh khi trạng thái đổi không.
7. **Response evidence:** vendor trả trạng thái `COMPLETED`, `PARTIAL`, `EXCEPTION_REVIEW` hay `PENDING` ở đâu, trên cơ sở nào.
8. **Deadline escalation:** khi vendor chậm, ai hỗ trợ bên chịu trách nhiệm trả lời kịp điều kiện luật.
9. **Downstream coordination:** kết quả được chuyển tới các subprocessor có liên quan theo cơ chế áp dụng.
10. **Retest after service change:** khi đổi provider, vùng lưu hoặc pipeline, workflow quyền vẫn chạy thực tế hay không.

**Không báo “đã xóa trên toàn hệ thống” chỉ từ HTTP 200 của một API delete.** Cần xem workflow, phạm vi, bản sao và thời điểm. Đồng thời một số hồ sơ có thể phải được giữ theo nghĩa vụ hợp lệ; cần giới hạn mục đích/quyền tương ứng thay vì tự xóa hoặc giữ tất cả.

## 18. Điều khoản cốt lõi số 6: thời hạn lưu giữ, xóa và kết thúc hợp đồng

Luồng chuyển có thể bắt đầu từ một request nhỏ nhưng tạo **nhiều bản sao**: queue, retry, log, AI prompts, embeddings, snapshot, backup, export và máy chủ subprocessor.

| Nơi chứa dữ liệu | Cần xác định | Hậu quả khi bỏ qua |
|---|---|---|
| **Primary processing store** | Mục đích, thời hạn/tiêu chí giữ, người có quyền. | Dữ liệu tồn tại vượt nhu cầu. |
| **Transport/queue** | TTL, retry, DLQ, xử lý lỗi. | Payload được giữ dai dẳng trong lỗi vận hành. |
| **Logs/telemetry** | Có ghi IP, email, raw body, token hay query? | Tạo kho PII ít được chú ý và nhiều người có quyền xem. |
| **Backups/replicas** | Vị trí, lịch restore, thời hạn, quyền truy cập. | Dữ liệu đã bị hạn chế/xóa sống lại khi khôi phục. |
| **AI datasets/embeddings** | Có liên kết danh tính, model training và dữ liệu dẫn xuất không? | Khó sửa/xóa và sử dụng ngoài mục đích. |
| **Exports/files** | Ai nhận, kênh, thời hạn và khả năng thu hồi. | Bản sao ngoài ranh giới hệ thống gốc. |
| **Subprocessor copies** | Bên phụ giữ gì, bao lâu, nghĩa vụ và bằng chứng xử lý. | Bên gửi không biết nơi dữ liệu đã đến. |

### Exit clause và thực thi

Khi hết hợp đồng hoặc không còn điều kiện chuyển, cần quy trình xác định **dữ liệu phải trả, chuyển, xóa, hạn chế, hoặc giữ hợp lệ theo ngoại lệ nào**. Bao gồm định danh trong backup/log, quyền service accounts, bản sao test và API/webhook. **“Đã hủy hợp đồng” không tự có nghĩa dữ liệu đã được xóa**.

### Đối soát backup

Nếu nghĩa vụ xử lý quyền hoặc termination có ngoại lệ đối với backup, cần mô tả **điều kiện truy cập, thời hạn, xử lý khi restore và bằng chứng**. Không quảng cáo “xóa tức thời ở mọi nơi” khi kiến trúc không đáp ứng thực sự.

## 19. Điều khoản cốt lõi số 7: yêu cầu cơ quan có thẩm quyền ở nơi nhận

Một rủi ro được cân nhắc trong một số cơ chế chuyển dữ liệu là khả năng **cơ quan công quyền ở nơi nhận yêu cầu truy cập** và liệu các biện pháp bảo vệ đã cam kết có hiệu lực trong bối cảnh pháp luật/thực tiễn đó hay không.

### Yêu cầu quy trình cần nghiên cứu

- **Ai tiếp nhận và đánh giá yêu cầu:** Legal/Privacy của bên nhận, người chịu trách nhiệm phản hồi.
- **Xác minh tính hợp lệ và thẩm quyền:** yêu cầu đến từ đâu, phạm vi và điều kiện luật nào.
- **Giới hạn dữ liệu cung cấp:** khi có thể/yêu cầu, tránh cung cấp ngoài phạm vi hợp lệ.
- **Khả năng phản đối/khiếu nại hoặc tìm biện pháp pháp lý khác** nếu pháp luật cho phép và phù hợp.
- **Thông báo cho bên gửi/chủ thể dữ liệu** khi pháp luật cho phép hoặc đòi hỏi; xử lý trường hợp bị cấm thông báo.
- **Lưu record và transparency evidence** phù hợp, không phơi bày dữ liệu nhạy cảm khác.
- **Phân biệt yêu cầu truy cập metadata, dữ liệu mã hóa và bản rõ**; khả năng vendor giải mã thực tế.
- **Điều kiện tạm dừng chuyển** nếu không thể duy trì mức bảo vệ được yêu cầu theo cơ chế áp dụng.

### Tránh hai lời hứa sai

- “Vendor cam kết **không bao giờ** cung cấp dữ liệu cho cơ quan nào” có thể không khả thi hoặc không hợp pháp trong một số tình huống.
- “Cơ quan có thể yêu cầu nên hợp đồng/biện pháp kỹ thuật hoàn toàn vô ích” cũng quá cực đoan; cần xem cụ thể quyền, phạm vi, hiệu lực kỹ thuật và các cơ chế bảo vệ.

**Luật nơi nhận và xung đột pháp luật cần được tư vấn theo thời điểm và thực tế.** Không tự mô tả một quốc gia là “an toàn tuyệt đối” hoặc “không thể chuyển bất cứ dữ liệu nào” mà không có cơ sở phù hợp.

## 20. Điều khoản cốt lõi số 8: audit, transparency và khả năng dừng luồng

Để một thỏa thuận không chỉ tồn tại trên giấy, cần có cách **phát hiện sai lệch và thực hiện quyền dừng** khi điều kiện chuyển không còn đáp ứng.

### Audit và assurance

| Bằng chứng | Có thể giúp xác nhận | Điều không chứng minh |
|---|---|---|
| Báo cáo kiểm soát độc lập phù hợp. | Một số control của vendor được đánh giá. | Mọi mục đích, field, role và subprocessor của LearnHub đã đúng. |
| Quyền audit theo hợp đồng. | Có cơ chế yêu cầu thông tin/kiểm tra. | Quyền sẽ tự thực hiện mà không có Owner/lịch. |
| Network/payload tests. | Dữ liệu gửi từ ứng dụng tới endpoint quan sát được. | Không có backend subprocessor khác. |
| Data flow và subprocessor list. | Chuỗi bên nhận được khai báo. | Đường xử lý thực tế không drift sau thay đổi. |
| Access logs. | Ai đã truy xuất resource theo quyền. | Dữ liệu đã được dùng đúng mục đích pháp lý. |
| DSAR/retention test. | Khả năng tìm và xử lý dữ liệu khi có yêu cầu. | Mọi bản sao/backup đã biến mất trong mọi trường hợp. |
| Incident drill. | Đầu mối và quy trình phản ứng thực thi được. | Sự cố ngoài kịch bản sẽ không xảy ra. |

### Suspension/termination

Phải biết **ai có thẩm quyền** tạm dừng truyền dữ liệu, tắt SDK, thu hồi credential, dừng job, yêu cầu vendor cô lập, thay kiến trúc hoặc chấm dứt hợp đồng nếu điều kiện không còn được đáp ứng. Không nên thiết kế hệ thống chỉ có một đường “always on” và không có phương án dừng có kiểm soát.

**Một bản hợp đồng thiếu quyền thực thi trong tình huống drift/sự cố có thể không bảo vệ được chủ thể đúng lúc.**

## 21. Biện pháp kỹ thuật số 1: mã hóa khi truyền và lưu

**Encryption in transit** (ví dụ TLS với cấu hình phù hợp) bảo vệ dữ liệu trên đường truyền; **encryption at rest** bảo vệ dữ liệu được lưu. Đây là biện pháp quan trọng nhưng cần phân biệt **ai có thể truy cập dữ liệu bản rõ**.

### Ba câu hỏi vượt lên trên “đã mã hóa chưa”

1. **Mã hóa ở đâu và giải mã ở đâu?** Dữ liệu có được giải mã trên hạ tầng vendor để xử lý nội dung không?
2. **Ai nắm khả năng giải mã?** Nhà cung cấp, bên gửi, dịch vụ KMS, nhân sự hỗ trợ hay nhiều bên?
3. **Phạm vi nào còn bản rõ?** Trong memory, log, debug dump, ứng dụng, backup, analytics và subprocessor.

| Kiến trúc minh họa | Giá trị bảo vệ | Hạn chế |
|---|---|---|
| TLS giữa LearnHub và vendor. | Giảm nguy cơ nghe lén/sửa đổi trên đường truyền. | Vendor tại điểm kết thúc TLS có thể nhận bản rõ. |
| Mã hóa dữ liệu lưu trên disk của vendor. | Giảm rủi ro mất thiết bị hoặc truy cập storage thô trong điều kiện phù hợp. | Nếu ứng dụng/vendor giữ khóa và giải mã, quyền truy cập ứng dụng vẫn quan trọng. |
| Mã hóa phía nguồn, vendor chỉ thấy ciphertext và không có khóa. | Có thể hạn chế khả năng bên nhận đọc nội dung đối với một số luồng. | Không phù hợp nếu vendor phải đọc nội dung để cung cấp chức năng; metadata vẫn có thể là PII. |
| Mã hóa field nhạy cảm riêng. | Giảm lộ khi chỉ một số dịch vụ cần trường đó. | Quản lý khóa, tra cứu và vòng đời bản sao phức tạp hơn. |

**Không viết “AES + TLS = transfer compliant”.** Hiệu lực pháp lý và thực tế của mã hóa phụ thuộc **bối cảnh, khả năng giải mã của bên nhận, thuật toán/cấu hình/quản lý khóa và nghĩa vụ khác**.

## 22. Biện pháp kỹ thuật số 2: quản lý khóa và tách quyền giải mã

Mã hóa dữ liệu mà **bên nhận giữ toàn bộ khóa giải mã** có thể giúp chống nhiều dạng tấn công, nhưng không ngăn bên nhận tự truy cập bản rõ khi cần dịch vụ. Vì vậy đánh giá safeguards phải bao gồm **key custody**.

### Mẫu câu hỏi thiết kế

| Vấn đề | Câu hỏi cần xác minh |
|---|---|
| **Key ownership** | Ai tạo, lưu, xoay vòng, thu hồi và phá hủy khóa? |
| **Access to decrypt** | Dịch vụ/người nào có thể yêu cầu giải mã; có JIT/SoD hay không? |
| **Separation of duties** | Người quản lý storage có được truy cập khóa và dữ liệu cùng lúc không? |
| **Key region** | Key material và metadata xử lý ở đâu, theo luật nào khi liên quan? |
| **Rotation/revocation** | Khi đổi vendor hoặc phát hiện lộ credential, quá trình vô hiệu hóa diễn ra thế nào? |
| **Backup of keys** | Bản sao khóa nằm ở đâu, giữ bao lâu, ai có thể phục hồi? |
| **Vendor-held keys** | Vendor có thể giải mã dữ liệu và tuân theo yêu cầu cung cấp không? |
| **End-to-end encryption** | Thực sự bên nhận nào có bản rõ; tính năng có cần server-side processing? |

### BYOK/HYOK không phải nhãn bảo đảm tuyệt đối

Các kiến trúc thường được tiếp thị dưới tên **bring your own key (BYOK)** hoặc **hold your own key (HYOK)** có thể khác nhau rất nhiều về **người có thể dùng khóa để giải mã**. Cần xem cách thực thi thật, không suy từ tên sản phẩm. Nếu vendor cần bản rõ để gợi ý bài học, **khóa do khách hàng tạo nhưng vendor vẫn có thể giải mã theo tác vụ** không đồng nghĩa vendor không thể tiếp cận dữ liệu.

## 23. Biện pháp kỹ thuật số 3: pseudonymization và tách bảng ánh xạ

**Pseudonymization (giả danh hóa)** thay thông tin nhận diện trực tiếp bằng mã/giá trị khác nhưng vẫn có khả năng liên kết trở lại khi có thông tin bổ sung. Nó thường **không tự biến dữ liệu thành ẩn danh**.

### Ví dụ

Thay vì gửi:

~~~json
{
  "learner_email": "learner@example.org",
  "course_ref": "PRIVACY-101",
  "session_count": 14,
  "support_ticket": "Sensitive free-text"
}
~~~

LearnHub có thể gửi một tập phân tích ít định danh hơn:

~~~json
{
  "analysis_subject_ref": "PSEUDO-27E8",
  "course_group": "DATA_PROTECTION",
  "weekly_activity_bucket": "10_TO_15"
}
~~~

### Điều kiện để biện pháp có ý nghĩa

- **Bảng ánh xạ** `PSEUDO-27E8 ↔ người học` được kiểm soát ở nơi khác với bên nhận khi thích hợp.
- Bên nhận không có **nguồn nối ngược** dễ dàng qua email, IP, timestamp chi tiết, thiết bị, dữ liệu khóa hiếm hoặc dữ liệu công khai.
- Mã không quá ổn định trên **nhiều mục đích** khiến dễ nối hành vi của người dùng.
- Có thể đạt mục đích phân tích bằng **tổng hợp** thay vì dữ liệu cá nhân cấp sự kiện không.
- Đã đánh giá nguy cơ nhóm nhỏ và **re-identification** theo recipient/thực tế.
- Tập dữ liệu ở nơi nhận vẫn được coi có thể là **dữ liệu cá nhân** khi luật áp dụng và khả năng nhận diện còn tồn tại.
- Có kế hoạch thực hiện quyền và retention cho dữ liệu gắn mã.

**Giả danh hóa là giảm rủi ro, không tự tạo cơ chế chuyển hoặc miễn nghĩa vụ chuyển dữ liệu.** Trường hợp dữ liệu đã thực sự ẩn danh phải được đánh giá theo tiêu chí và bối cảnh luật cụ thể, không chỉ xóa tên/email.

## 24. Biện pháp kỹ thuật số 4: phân quyền, need-to-know và quyền truy cập tạm

Ngay cả với cơ chế chuyển hợp lệ và hợp đồng đúng, một tài khoản của vendor có quyền `READ_ALL_CUSTOMERS` có thể mở rộng nguy cơ một cách không cần thiết.

### Các quyền cần tách

- **Read vs update vs export vs share vs delete** — một quyền xem không tự có quyền tải CSV.
- **Raw user data vs aggregate** — analyst không tự cần toàn bộ dữ liệu gốc.
- **Source vs identity mapping** — người tính KPI không tự cần ánh xạ danh tính.
- **B2B program vs B2C private purchases** — email giống nhau không tạo quyền xem chéo.
- **Support ticket assignment** — agent chỉ xử lý vụ việc được giao.
- **Routine role vs emergency role** — quyền sự cố không duy trì thường trực.
- **Human access vs service-to-service access** — máy không được nhận token quyền toàn cục.
- **Key administrator vs data reader** — cân nhắc tách khả năng giải mã và quyền đọc.

### Just-in-time và break-glass

Quyền **JIT** có thể giới hạn người truy cập và thời hạn theo incident/ticket. **Break-glass** có thể cần cho khẩn cấp với scope, xác thực, audit và hậu kiểm. Nhưng **không phải một giấy phép xử lý ngoài mục đích hoặc bỏ qua luật chuyển**. Sau khi kết thúc phải thu hồi role, token, session và xử lý bản export phù hợp.

## 25. Biện pháp kỹ thuật số 5: giảm dữ liệu và xử lý tại nguồn

Khi dữ liệu không cần rời khỏi một khu vực hoặc tổ chức, **giảm hoặc loại bỏ luồng chuyển** có thể tốt hơn thêm nhiều điều khoản nhưng vẫn gửi thông tin nhạy cảm.

### Một bậc thang thiết kế

1. **Không cần dữ liệu**: chỉ gửi request “hãy gửi mẫu thư X đến destination đã xác minh”, không gửi full learner profile.
2. **Chỉ gửi trạng thái/kết quả**: ví dụ `completion_state` thay vì câu trả lời bài thi.
3. **Aggregate có bảo vệ suy luận**: báo cáo hoàn thành theo chương trình với kiểm tra nhóm nhỏ/bộ lọc.
4. **Pseudonymized data**: mã thay danh tính trực tiếp, tách bảng ánh xạ khi có thể.
5. **Field-level minimization**: chỉ trường cần, giảm độ chính xác thời gian/vị trí.
6. **Compute near source**: thực hiện phân tích ở nơi dữ liệu hiện diện, chỉ chuyển kết quả phù hợp khi được đánh giá.
7. **Full identifiable data**: chỉ khi có nhu cầu thật, cơ chế/điều kiện hợp lệ và safeguards tương xứng.

**Không có bậc nào tự hợp pháp nếu purpose/căn cứ chưa được đánh giá.** Hãy xác định tính cần thiết trước, rồi chọn kiến trúc tối thiểu.

### Ví dụ

Đội Data muốn đánh giá tỷ lệ hoàn thành khóa; nếu đủ dùng `course_ref + total_assigned + total_completed` theo kỳ, không nhất thiết gửi danh sách email, IP và điểm học của từng người sang dịch vụ BI nước ngoài.

## 26. Biện pháp tổ chức: con người, đào tạo và quy trình

Điều khoản bảo mật ký bởi pháp nhân không tự đảm bảo **nhân viên và đối tác phụ** chỉ sử dụng dữ liệu đúng nhiệm vụ. Cần cơ chế quản trị phù hợp:

| Kiểm soát tổ chức | Tác dụng | Bằng chứng |
|---|---|---|
| **Owner và RACI** | Có người chịu trách nhiệm mỗi luồng/điều kiện. | Registry, approvals, escalation. |
| **Đào tạo nhân viên xử lý dữ liệu** | Hiểu giới hạn mục đích, tenant, export, privacy harm. | Nội dung, tỷ lệ hoàn thành, đánh giá hiệu quả. |
| **Phê duyệt truy cập nhạy cảm** | Giảm quyền thừa; kiểm soát người hỗ trợ từ xa. | JIT records, access reviews, role policies. |
| **Vendor/subprocessor monitoring** | Phát hiện bên nhận/địa điểm/xử lý mới. | Notices, contractual register, review outcomes. |
| **Change management** | Không tự bật SDK/AI/event mới vượt scope. | Diff, release gate, payload regression. |
| **Incident tabletop/exercise** | Kiểm tra phối hợp nhiều nước/bên nhận. | Findings và remediation. |
| **Rights workflow** | Chuyển yêu cầu sửa/xóa/hạn chế qua chuỗi. | Test DSAR, vendor confirmations. |
| **Audit và đánh giá định kỳ** | Kiểm tra safeguards còn hiệu lực, không chỉ tồn tại trên giấy. | Versioned evidence và ngày review. |
| **Exit plan** | Có đường dừng chuyển và xử lý bản sao. | Offboarding checklist, token revocation. |

**Đào tạo không thay kiểm soát kỹ thuật.** Một nhân viên đã ký NDA vẫn có thể xuất nhầm file nếu hệ thống cấp quyền `EXPORT_ALL` và không giới hạn recipient.

## 27. Kiến trúc dữ liệu: localization, regional processing và remote support

Một yêu cầu dữ liệu lưu hoặc xử lý tại nơi cụ thể có thể liên quan pháp luật/hợp đồng, nhưng kiến trúc “đặt database trong nước” vẫn cần kiểm tra **mọi điểm dữ liệu được tiếp cận/sao chép**.

### So sánh cấu trúc

| Kiến trúc | Lợi ích có thể có | Rủi ro cần kiểm tra |
|---|---|---|
| **Lưu và xử lý tại nguồn** | Giảm một số luồng chuyển và bản sao. | Vendor/remote support vẫn có thể truy cập, SDK vẫn gửi event. |
| **Regional SaaS instance** | Giới hạn nơi xử lý chính theo cấu hình. | Log, backup, telemetry, subprocessor, failover ở nơi khác. |
| **Data proxy/tokenization layer** | Giảm định danh trước khi gọi dịch vụ nước ngoài. | Proxy giữ mapping; vendor có metadata đủ tái nhận diện không? |
| **Customer-managed encryption** | Có thể giảm một số nguy cơ giải mã trái phép. | Vendor có còn quyền giải mã qua service không? |
| **Federated/edge computation** | Một số tính toán ở nơi nguồn. | Gradients/output/metadata vẫn có thể chứa thông tin nhạy cảm. |
| **Cross-border remote access với JIT** | Hạn chế người và thời gian truy cập, tránh bản sao không cần. | Luật áp dụng cho remote access, nội dung màn hình, screenshot/log. |
| **Local aggregate + external analytics** | Giảm dữ liệu per-user được chuyển. | Bộ lọc nhóm nhỏ hoặc kết hợp nguồn tái nhận diện. |

**Local storage không tự bằng “không có chuyển dữ liệu”**. Cần kiểm tra quyền hỗ trợ, routing, observability, backups, content delivery, AI calls và tài liệu/lệnh debug.

## 28. Biện pháp bổ sung có thể hiệu quả hoặc không hiệu quả tùy use case

Một vấn đề trọng tâm của transfer assessment là **biện pháp bổ sung có thực sự xử lý được rủi ro ở nơi nhận hay không**.

| Bối cảnh | Biện pháp có thể có giá trị | Giới hạn cần nêu |
|---|---|---|
| Vendor chỉ lưu ciphertext, không có khả năng giải mã. | Mã hóa mạnh trước chuyển, tách khóa và quyền giải mã khỏi vendor. | Metadata/traffic pattern vẫn có thể nhận diện; chức năng không cần bản rõ. |
| Vendor xử lý email để gửi. | TLS, tối thiểu hóa nội dung, hạn chế log, quyền truy cập. | Vendor có thể cần email đích bản rõ để gửi thư; mã hóa at rest không chặn mọi quyền truy cập. |
| Phân tích số liệu tổng hợp. | Tổng hợp tại nguồn, hạn chế nhóm nhỏ, giảm chính xác, tách mapping. | Thống kê vẫn có thể suy ra cá nhân khi recipient có dữ liệu khác. |
| Hỗ trợ chẩn đoán lỗi từ xa. | JIT, screen masking, correlation ID, log allowlist, recording có kiểm soát. | Người được cấp quyền có thể nhìn bản rõ; cần kiểm tra luật/tiếp cận. |
| AI inference qua API nước ngoài. | Redact dữ liệu, giới hạn prompt, tùy chọn không lưu khi được xác minh, đánh giá hợp đồng. | Nếu model cần hiểu nội dung cá nhân, provider có thể xử lý bản rõ, output/embeddings là dữ liệu dẫn xuất. |
| Hạ tầng có nguy cơ yêu cầu tiếp cận bắt buộc. | Xem luật nơi nhận, key separation, hợp đồng về yêu cầu cơ quan, tính khả thi kỹ thuật. | Chỉ viết “chúng tôi phản đối mọi yêu cầu” không bảo đảm không phải cung cấp. |

Nếu **không có bộ biện pháp đủ đáp ứng điều kiện phải có**, đáp án có thể là **không thực hiện transfer, thay vendor, thay data flow hoặc xử lý tại nguồn**. Không hạ yêu cầu chỉ vì đã đầu tư vào tích hợp.

## 29. Transfer register: sổ theo dõi phải phản ánh từng luồng, không chỉ từng vendor

Một tổ chức có thể dùng cùng Vendor X cho **gửi email**, **phân tích mở thư** và **AI marketing**, nhưng cơ chế/điều kiện chuyển và dữ liệu có thể khác nhau. **Một dòng “Vendor X — approved” là quá thô** để biết hoạt động nào thực sự được đánh giá.

### Mẫu trường trong transfer register

| Trường | Vai trò | Ví dụ minh họa |
|---|---|---|
| `transfer_id` | ID riêng của luồng. | `TRF-NOTIFY-001`. |
| `processing_activity` | Mục đích đã được đánh giá. | Gửi thông báo khóa học. |
| `exporter/importer` | Pháp nhân/đơn vị gửi và nhận. | LearnHub / service provider. |
| `legal_roles` | Controller/processor hoặc tư cách tương ứng theo luật. | `PENDING_ROLE_REVIEW` nếu chưa xác minh. |
| `source_and_destination` | Nơi dữ liệu phát sinh, đến, lưu, hỗ trợ và backup. | App service → email gateway → log processor. |
| `data_subjects` | Ai bị ảnh hưởng? | Người học B2C/B2B. |
| `data_categories` | Field, mức nhận diện/nhạy cảm, dẫn xuất. | Email đích, template ID. |
| `purpose_and_basis` | Mục đích, điều kiện xử lý theo luật. | Tham chiếu hồ sơ hoạt động. |
| `transfer_mechanism` | Cơ chế/điều kiện riêng theo luật áp dụng. | `PENDING_LEGAL_CONFIRMATION` nếu chưa đủ. |
| `contract_and_annex_version` | Điều khoản, phụ lục và ngày hiệu lực. | Bản thỏa thuận áp dụng cho scope này. |
| `tia_or_impact_review` | Phân tích rủi ro và biện pháp bổ sung khi cần. | Quyết định/phiên bản, Owner. |
| `technical_safeguards` | Mã hóa, quyền, giảm field, KMS, log. | Payload allowlist + TLS + JIT. |
| `onward_transfers` | Chuỗi subprocessor/recipient, điều kiện. | Log subprocessor có nơi xử lý riêng. |
| `retention_and_rights` | Quy tắc giữ, xóa, sửa, downstream. | Policy ref + test results. |
| `monitoring_and_expiry` | Trigger xem lại, Owner, ngày kiểm tra. | Mỗi thay đổi SDK/recipient/purpose. |
| `release_decision` | APPROVED/BLOCKED/CONDITIONAL theo scope. | Không ghi “approved forever”. |

### Các nguyên tắc quản trị register

- Có **một ID cho từng hoạt động/đường chuyển** đủ khác nhau; tránh trùng lặp vô nghĩa nhưng không gộp mục đích.
- **PENDING là PENDING**: không thể đổi thành OK chỉ vì vendor có chứng nhận an toàn.
- Lưu **phiên bản và bằng chứng**, không chỉ trạng thái cuối.
- Phân quyền quyền xem register vì bản đồ luồng, hợp đồng và danh sách bên nhận có thể nhạy cảm.
- Đối chiếu với **runtime telemetry, data catalog, contract, subprocessor notices và quyền chủ thể**.
- Có trigger khi đổi vendor, purpose, data, nơi, key custody, retention, AI model hoặc legal framework.

## 30. Mẫu YAML: hồ sơ điều khoản và biện pháp của một luồng

Ví dụ này là **mẫu quản trị DRAFT**, không phải SCC, DPA hoặc hồ sơ pháp luật đã được phê duyệt. Tên trường giúp kết nối quyết định pháp lý với kiểm soát thực thi.

~~~yaml
transfer_id: TRF-LEARNHUB-NOTIFICATION-001
service_name: SECURITY_DATA_PROTECTION_PRIVACY
module_area: CROSS_BORDER_DATA_TRANSFERS
governance_state: DRAFT_BLOCKED_PENDING_REQUIRED_REVIEWS

processing_activity:
  id: SERVICE_COURSE_NOTIFICATIONS
  purpose: send_necessary_service_messages_to_verified_recipients
  basis_and_legal_conditions_ref: PENDING_LEGAL_REVIEW
  notice_and_choice_ref: PENDING_CONTEXT_REVIEW
  subjects:
    - b2c_learners
    - learners_in_assigned_b2b_programs

source:
  operator: learnhub_notification_service
  country_or_region: TO_BE_CONFIRMED
  controller_processor_role: PENDING_ACTIVITY_ROLE_ASSESSMENT

recipient:
  service: example_mail_processor
  legal_entity_ref: PENDING_VENDOR_DETAILS
  country_or_region: PENDING_LOCATION_MAP
  role: PENDING_ACTIVITY_ROLE_ASSESSMENT
  onward_transfer_register_ref: PENDING_SUBPROCESSOR_LIST

data_contract:
  allowed_fields:
    - verified_destination_reference
    - template_id
    - assigned_course_reference_if_needed
    - notification_due_date_if_needed
  forbidden_by_default:
    - support_ticket_free_text
    - full_b2c_purchase_history
    - raw_exam_answers
    - ai_dropout_risk_score
    - raw_authentication_tokens
  field_allowlist_required_at_source: true

legal_transfer:
  applicable_frameworks: PENDING_LEGAL_REVIEW
  transfer_definition_assessment: PENDING_LEGAL_REVIEW
  permitted_mechanism_or_condition: PENDING_LEGAL_REVIEW
  contract_ref: PENDING_APPLICABLE_AGREEMENT
  annex_and_module_ref: PENDING_IF_APPLICABLE
  transfer_impact_review_ref: PENDING_IF_REQUIRED
  mandatory_documentation_or_notice: PENDING_IF_APPLICABLE

safeguards:
  transport_encryption: REQUIRED_WITH_APPROVED_CONFIGURATION
  storage_encryption: REQUIRED_AS_RISK_APPROPRIATE
  key_custody_review: PENDING
  access_principle: least_privilege_and_need_to_know
  tenant_and_recipient_scope: server_verified
  vendor_admin_access: time_bounded_and_reviewed
  audit_raw_personal_payload: prohibited_by_default
  pseudonymization_or_aggregation: REVIEW_FOR_FEASIBILITY

lifecycle:
  log_queue_backup_retention: PENDING_CONTRACT_AND_TECH_REVIEW
  rights_workflow_ref: PRIVACY_REQUESTS
  deletion_offboarding_plan_ref: PENDING
  incident_notification_ref: PENDING_CONTRACTUAL_REVIEW

verification:
  payload_contract_test: REQUIRED
  onward_transfer_fact_check: REQUIRED
  rights_and_deletion_test: REQUIRED_IF_RELEVANT
  runtime_data_flow_check: REQUIRED
  legal_and_security_approval: PENDING

release_gate: BLOCK_UNTIL_REQUIRED_CONDITIONS_PASS
review_triggers:
  - purpose_change
  - data_category_change
  - new_vendor_or_subprocessor
  - new_processing_location
  - remote_support_access_change
  - government_request_or_law_change_relevant_to_assessment
  - ai_processing_or_model_usage_change
  - key_custody_or_security_change
  - retention_or_rights_change
  - contract_or_transfer_mechanism_change
~~~

### Điều mẫu không thể tự chứng minh

- `REQUIRED_WITH_APPROVED_CONFIGURATION` là **một yêu cầu**; cần test TLS/cấu hình, không phải bằng chứng.
- `PENDING_LEGAL_REVIEW` không được thay bằng cơ chế lấy trên mạng theo cảm tính.
- `source.country_or_region` và `recipient.country_or_region` không đủ nếu còn remote support, log/backup và onward transfer.
- `forbidden_by_default` phải xuất hiện trong **serializer, API/SDK contract và tests**, không chỉ bản mô tả.
- `release_gate` phải chặn thật tại nơi có thể bật luồng, kể cả **remote feature flag**, không chỉ CI của một repository.

## 31. Mẫu ma trận phụ lục hợp đồng và bằng chứng kiểm tra

Đây là **checklist biên soạn/phản biện điều khoản**, không phải lời văn pháp lý chuẩn để ký trực tiếp.

| Điều khoản cần quy định | Cam kết nên làm rõ | Kiểm chứng thực tế |
|---|---|---|
| Mục đích và chỉ dẫn | Chỉ các hoạt động/field/recipient có scope, cấm dùng độc lập ngoài điều kiện. | Payload diff, mục đích đã được đánh giá. |
| Vai trò của các bên | Tư cách và nghĩa vụ theo từng hoạt động và cơ chế luật. | Transfer register, hợp đồng, sơ đồ quyết định mục đích. |
| Bảo mật/tính toàn vẹn | Các control phải áp dụng, cách xử lý lỗi/cấu hình yếu. | Security evidence và test. |
| Mã hóa/quản lý khóa | Ai mã hóa, ai có thể giải mã, quyền/rotation và backup. | Architecture/KMS review, access review. |
| Đăng ký subprocessor | Cơ chế thông báo/chấp thuận/phản đối, chuyển tiếp và trách nhiệm. | Changelog, recipient map, hợp đồng chuỗi. |
| Remote access | Vai trò, quốc gia, dữ liệu, thời hạn, giám sát và export. | IAM/JIT logs và support access test. |
| Truy cập công quyền | Quy trình xem xét tính hợp lệ, phản đối/thông báo trong giới hạn luật. | Policy, contact và drill. |
| Quyền cá nhân | Cách nhận/yêu cầu tìm/sửa/xóa/hạn chế/chuyển tiếp đến bên phụ. | DSAR end-to-end test. |
| Incident | Trách nhiệm, thời điểm, thông tin và bảo toàn chứng cứ theo điều kiện. | Tabletop và ticket response. |
| Retention và exit | TTL của data/log/queue/backup, xóa/trả/giới hạn khi kết thúc. | Config, xác nhận và restore tests. |
| Kiểm toán và transparency | Quyền xem compliance, báo cáo thay đổi và bằng chứng. | Review outcome, điều kiện kiểm tra. |
| Tạm dừng/thay thế | Cơ chế dừng transfer khi không đáp ứng điều kiện và xử lý dữ liệu tồn dư. | Kill switch, rollback/offboarding plan. |

**Biện pháp không nên chỉ ghi “industry standard”** nếu không có baseline hoặc cách xác minh. Mặt khác, hợp đồng không nhất thiết công bố khóa bí mật, kiến trúc chi tiết nhạy cảm cho tất cả người xem; cần cân đối giữa minh bạch kiểm soát và bảo mật hệ thống.

## 32. Giả mã cổng phê duyệt chuyển dữ liệu theo luồng

Mẫu sau giúp minh họa việc một ứng dụng có thể gắn **kết quả review có thẩm quyền** với **quyền và payload thực tế**. Nó không thể tự kết luận luật hay thay chuyên gia.

~~~text
function authorizeCrossBorderFlow(flowId, actorContext, request):
    flow = governedTransferRegister.lookup(flowId)
    if flow is null:
        return BLOCK("UNKNOWN_TRANSFER_FLOW")

    if flow.releaseState != "APPROVED_FOR_THIS_SCOPE":
        return BLOCK("TRANSFER_NOT_APPROVED_FOR_SCOPE")

    if flow.legalConditionsReview.isPendingOrExpired:
        return BLOCK("LEGAL_CONDITIONS_UNRESOLVED")

    if flow.contractVersion != activeContractFor(flow.recipient):
        return BLOCK("CONTRACT_SCOPE_OR_VERSION_MISMATCH")

    if not flow.onwardTransferChain.isWithinApprovedScope:
        return BLOCK("RECIPIENT_CHAIN_UNREVIEWED")

    actor = trustedIdentityService.verify(actorContext)
    if actor is null or not actor.canInvoke(flow.processingActivity):
        return BLOCK("UNAUTHORIZED_ACTOR_OR_PURPOSE")

    requested = validateRequestSchema(request)
    if requested.containsFieldsOutside(flow.allowedDataFields):
        return BLOCK("UNAPPROVED_DATA_FIELDS")

    if not trustedScopeService.matchesTenantAndSubject(
        actor,
        requested.subjectRefs,
        flow.approvedScope
    ):
        return BLOCK("SUBJECT_OR_TENANT_OUTSIDE_SCOPE")

    if not flow.technicalControls.verifiedForActiveVersion:
        return BLOCK("SAFETY_CONTROLS_NOT_VERIFIED")

    if flow.requiresValidChoiceState:
        if not trustedChoiceService.checkCurrentState(
            requested.subjectRefs,
            flow.processingActivity
        ):
            return BLOCK("CHOICE_CONDITION_NOT_MET")

    payload = buildFieldAllowlistedPayload(requested, flow.allowedDataFields)
    recipientEndpoint = trustedRecipientRegistry.resolve(flow.recipient)

    sendResult = secureSender.send(recipientEndpoint, payload)
    minimizedAudit(
        flowRef=flow.id,
        actorRef=actor.auditRef,
        recipientRef=flow.recipient,
        schemaVersion=flow.fieldSetVersion,
        result=sendResult.status,
        withoutRawPersonalPayload=true
    )

    return sendResult.safePublicResult()
~~~

### Giới hạn của giả mã

- Nó **đọc quyết định pháp lý đã có**, không tự cho biết SCC, adequacy hay ngoại lệ nào thực sự phù hợp.
- Luật thay đổi, vendor/subprocessor đổi hoặc nơi xử lý đổi phải **kích hoạt review**, không chỉ kiểm tra TTL token.
- Một API service có thể gửi dữ liệu qua kênh khác không đi qua cổng này; phải kiểm soát **mọi đường**.
- Cần kiểm tra cạnh tranh giữa thu hồi quyền và request đang chạy, queue retry, cache, logging, DLQ và webhook.
- `sendResult.status=SUCCESS` không chứng minh dữ liệu đã được xóa tại vendor sau khi hết mục đích.
- Có thể cần **chặn ở tầng tích hợp/egress** và kiểm soát hợp đồng, không chỉ một hàm ứng dụng.

## 33. Quản lý thay đổi: từ thời điểm approved đến lúc phải đánh giá lại

Một transfer có thể **được phê duyệt tại phiên bản v1** nhưng không còn nằm trong scope khi vendor bật AI training hoặc thuê subprocessor khác.

### Trigger bắt buộc đưa vào quy trình rà soát

| Trigger | Điều cần xem lại |
|---|---|
| **New data fields** | Data minimization, tính nhạy cảm, notice, purpose và appendices. |
| **New purpose** | Căn cứ/điều kiện, vai trò, quyền, tác hại và cơ chế transfer. |
| **New recipient/subprocessor** | Onward transfer, hợp đồng, vị trí, bảo mật, quyền. |
| **New region/remote support** | Luật nguồn/đích, key custody, access, backup. |
| **New AI feature/model version** | Prompt, training, embeddings, outputs, retention, quyền/giải thích. |
| **Security control change** | Hiệu lực mã hóa, IAM, quyền giải mã, audit. |
| **Contract/mechanism change** | Văn bản còn hiệu lực, module, điều kiện mới và phạm vi. |
| **Legal development relevant to flow** | Cơ chế chuyển còn phù hợp, TIA/safeguards có cần đổi? |
| **Rights/retention change** | Xóa/sửa, backup, quyền của cá nhân, offboarding. |
| **Incident/vendor noncompliance** | Dừng/khắc phục, đánh giá tác hại và nghĩa vụ theo luật. |
| **New B2B reporting recipient** | Tenant/program scope, mục đích chia sẻ, khả năng gây tác hại. |

### Khi nào phải dừng/đổi kiến trúc?

Nếu cơ chế không còn áp dụng hoặc biện pháp không đủ với luồng cụ thể, cần cân nhắc **giảm dữ liệu, thay recipient/region, mã hóa tại nguồn, xử lý nội bộ, hoãn tính năng hoặc ngừng chuyển** theo điều kiện thực tế. Không tự đổi contract status thành “đã đánh giá” để giữ kế hoạch release.

## 34. Case study LearnHub: email provider nước ngoài và chuỗi log

### 34.1. Bối cảnh giả định

LearnHub muốn gửi nhắc hạn bài học tới người dùng B2C và học viên B2B. Vendor MailHub-X là dịch vụ giả định có máy chủ gửi thư tại quốc gia khác. API gửi thư chỉ cần destination reference và template ID; nhưng tính năng “engagement analytics” mặc định có thể gửi IP, device ID, mở thư, click URL và course title. Vendor dự kiến thêm một subprocessor xử lý log ở địa điểm khác.

**Mục đích dự kiến:** gửi thông báo dịch vụ theo hoạt động đã được xác định. **Điều chưa được duyệt:** phân tích hành vi tiếp thị hoặc sử dụng log của người học cho mục đích riêng.

### 34.2. Tách luồng trước khi chọn biện pháp

| Luồng | Data | Recipient | Vấn đề cần quyết định |
|---|---|---|---|
| **F1 — Gửi thông báo cốt lõi** | Destination, template, thông tin hạn thật sự cần. | Email delivery processor. | Cơ chế/điều kiện chuyển và contract cho hoạt động này. |
| **F2 — Tracking open/click** | IP, device ID, event, URL. | Analytics system/chain của vendor. | Mục đích mới? Điều kiện/notice/choice? Cần thật không? |
| **F3 — Log hỗ trợ** | Request ID, lỗi, có thể chứa email trong payload lỗi. | Support/log subprocessor khác region. | Trường tối thiểu, vị trí, access, TTL, onward transfer. |
| **F4 — Reporting B2B** | Trạng thái hoàn thành thuộc chương trình. | Admin doanh nghiệp đã được ủy quyền. | Đây là **recipient và scope khác**, không tự gộp với F1–F3. |
| **F5 — AI message personalization** | Dữ liệu hành vi/prompt và output. | AI provider nếu dùng. | Hoạt động mới cần review riêng, không nằm trong hợp đồng gửi thư mặc định. |

### 34.3. Rủi ro và safeguards

| Rủi ro | Biện pháp đề xuất | Kiểm tra |
|---|---|---|
| Gửi full learner profile thay vì email. | Field allowlist và DTO riêng cho notification. | Payload diff với dữ liệu giả. |
| Vendor tự thu open/click data. | Tắt auto-tracking khi không cần/chưa đủ điều kiện; purpose gating. | Network test, config, SDK release test. |
| Subprocessor nhận log có raw email. | Giảm log, pseudonymization khi phù hợp, điều khoản onward transfer. | Log field audit, danh sách subprocessor và TTL. |
| Remote support đọc mọi người học. | IAM/JIT, hạn chế ticket/actor, audit có giới hạn. | Quyền support và hậu kiểm. |
| Log ở khu vực khác. | Xác minh luật và điều kiện chuyển, bảo vệ, recipient/region. | Transfer register/TIA review khi áp dụng. |
| Người học rút lựa chọn tùy chọn nhưng SDK vẫn chạy. | Choice state server/client và kiểm soát queue/vendor. | End-to-end tests sau thay đổi trạng thái. |
| Khách hàng B2B nhận dữ liệu cá nhân B2C. | Scope theo tenant/program, chỉ trường báo cáo hợp lệ. | Negative tests cross-tenant và account linking. |
| Vendor đổi chính sách dùng dữ liệu cho AI. | Trigger legal/privacy review, chặn tính năng mới. | Contract diff và behavior verification. |

### 34.4. Phân vai và quyết định

Business Owner xác nhận **nhắc hạn học là mục đích cần thiết** trong use case giả định; Data Owner chọn tập trường tối thiểu; Engineering kiểm thử API và điểm egress; Security xem IAM, mã hóa/key, log và subprocessor; Privacy/Legal xác định luật, cơ chế chuyển, điều khoản/đánh giá và thông báo cần thiết. Procurement theo dõi hợp đồng và nghĩa vụ vendor.

**Không kết luận “được phép chuyển” chỉ từ việc đã ký NDA hoặc đã chọn TLS.** Quyết định phát hành phải có scope riêng cho F1, F2, F3, F4, F5; không được dùng phê duyệt F1 để hợp thức hóa F2/F5.

### 34.5. Phương án release có điều kiện

- **F1:** có thể tiến hành nếu các điều kiện pháp lý và controls thực tế cho F1 đã được đánh giá/đáp ứng.
- **F2:** chưa bật nếu chưa làm rõ mục đích, điều kiện và lựa chọn/tracking khi liên quan.
- **F3:** chỉ mở khi chuỗi subprocessor/region/retention/support access đủ facts và đáp ứng yêu cầu.
- **F4:** tách khỏi vendor email; báo cáo theo quyền doanh nghiệp cần review độc lập.
- **F5:** là dự án riêng về AI/data flow, chưa tự bật.

Khi thông tin về nơi log hoặc thời hạn còn là `PENDING`, không nên ghi chung “Vendor approved” cho toàn bộ hoạt động.

### 34.6. Nếu thay đổi đã diễn ra trước khi review

1. Xác minh field nào thực sự được gửi, từ khi nào, cho bên nhận nào.
2. Cô lập tracking/recipient ngoài scope khi có thể; giữ chức năng thiết yếu theo điều kiện.
3. Bảo toàn bằng chứng cần thiết trong kênh có quyền, không phát tán raw PII.
4. Chuyển Privacy/Legal/Security đánh giá rủi ro, sự cố và nghĩa vụ liên quan.
5. Yêu cầu vendor làm rõ các bản sao và phương án xử lý/hạn chế/xóa hợp lệ.
6. Sửa contract, schema, controls và regression test; không phê duyệt hồi tố để che việc thiếu review.
7. Cập nhật transfer register, owner và trigger giám sát tiếp tục.

**Kết luận case:** một nhà cung cấp có thể là **nhiều luồng chuyển dữ liệu khác nhau**, mỗi luồng cần cơ chế, hợp đồng và safeguards theo đúng mục đích/recipient.

## 35. Case study phụ: dữ liệu lưu trong nước nhưng vendor hỗ trợ từ nước ngoài

### 35.1. Bối cảnh giả định

LearnHub lưu database tiến độ tại một vùng hạ tầng trong nước. Một đội kỹ sư của nhà cung cấp ở nước khác hỗ trợ chẩn đoán lỗi đồng bộ theo ticket. Giao diện hỗ trợ có thể hiển thị `learner_ref`, email, trạng thái khóa và một số thông tin bài làm. Đội Product cho rằng **không có vấn đề chuyển dữ liệu vì database không rời khu vực lưu trữ**.

**Cần phân biệt: vị trí lưu của database, nơi người có quyền nhìn thấy bản rõ, đường log/recording và khả năng sao chép.** Việc remote support có cấu thành transfer theo một chế độ luật nào, và nghĩa vụ tương ứng, là vấn đề cần xác minh theo luật áp dụng.

### 35.2. Ba kiến trúc hỗ trợ

| Kiến trúc | Dữ liệu tiếp cận | Rủi ro cần kiểm tra | Biện pháp có thể xem |
|---|---|---|---|
| **A — Full database read** | Vendor support có quyền đọc toàn bộ learner profile. | Quyền quá rộng, khó giới hạn tenant, export và purpose. | Không chọn khi nhiệm vụ có thể hoàn thành bằng dữ liệu ít hơn. |
| **B — Ticket-scoped diagnostic view** | Chỉ request ID, mã lỗi, trạng thái khóa và khoảng thời gian liên quan. | Cần bảo đảm dữ liệu thật không xuất hiện trong tooltip/log/response. | Field allowlist, JIT, screen masking, audit. |
| **C — Local diagnosis, remote receives summary** | Kỹ sư nội bộ chạy kiểm tra và gửi kết quả đã giảm dữ liệu. | Kết quả có tái nhận diện hoặc chứa payload thừa không? | Aggregate/diagnostic reference, tối thiểu hóa. |

### 35.3. Những câu hỏi phải có trước khi bật quyền

1. Vendor support có tư cách/vai trò pháp lý gì với hoạt động này?
2. Nhân viên ở nước khác **chỉ xem màn hình hay có thể lưu screenshot, copy, export**?
3. Có quay màn hình hoặc dùng công cụ hỗ trợ của bên thứ ba không?
4. Vị trí xử lý log, recording, session metadata và clipboard sync ở đâu?
5. Dữ liệu Support có bao gồm **ticket chứa thông tin sức khỏe, người thứ ba, điểm AI** không?
6. Có thể thay bằng **mã lỗi/correlation ID** hoặc chạy kiểm tra tại nguồn không?
7. Điều kiện luật/transfer, hợp đồng, role/subprocessor và TIA khi cần đã được đánh giá?
8. Có xác thực, **JIT, approved ticket, giới hạn tenant/subject/time và cảnh báo**?
9. Quyền hết hạn khi ticket đóng hay nhân viên đổi ca không?
10. Có thể kiểm chứng việc dừng quyền và xử lý bản copy trong điều tra không?

### 35.4. Quyết định minh họa

Thay vì `DB_READ_ALL`, lựa chọn có thể là một **diagnostic endpoint** chỉ trả `request_ref`, `course_ref`, `error_code` và trạng thái xử lý; kỹ sư nội bộ xử lý phần chứa thông tin cá nhân sâu hơn khi cần. Nếu vẫn phải mở dữ liệu ở nước ngoài, tổ chức cần đánh giá **cơ chế/điều kiện theo luật và hiệu lực safeguards**, không chỉ gắn `JIT=true`.

### 35.5. Điều không thể kết luận

- “Server ở Việt Nam nên chắc chắn không có yếu tố chuyển” — quá đơn giản, không phản ánh remote access và luật.
- “Mọi phiên remote support đều chịu cùng một cơ chế chuyển” — cũng không có cơ sở khi chưa xét luật/bên nhận.
- “Đã có VPN + MFA nên đủ tất cả nghĩa vụ” — giải quyết một phần an toàn, không giải quyết mục đích, pháp lý, quyền và data minimization.

**Bài học:** dữ liệu ở đâu là một facts; **ai có thể biết/nhận bản rõ từ đâu** là facts khác. Cần cả hai cho đánh giá cross-border.

## 36. RACI: phân công trách nhiệm đối với điều khoản và safeguards

Bảng là **ví dụ nội bộ**, không thay trách nhiệm pháp lý của controller/processor hay thẩm quyền cơ quan có quy định. **R** = thực hiện; **A** = chịu trách nhiệm kết quả trong quy trình; **C** = tham vấn; **I** = được thông báo.

| Hoạt động | Product/Business Owner | Data Owner | Privacy/Legal | Security | Engineering/Ops | Vendor/Procurement |
|---|---|---|---|---|---|---|
| Mô tả mục đích và nhu cầu chuyển. | **A/R** | C | C | I | C | I |
| Vẽ data flow và data/recipient inventory. | R | **A** dữ liệu | C | C | **R** kỹ thuật | R thông tin vendor |
| Xác định luật áp dụng, vai trò, cơ chế và điều kiện. | C | C | **A/R** chuyên môn | C | C | C |
| Soạn/review hợp đồng/SCC/phụ lục theo cơ chế tương ứng. | C | C | **A/R** chuyên môn | C | C | **R** điều phối hợp đồng |
| Đánh giá rủi ro/TIA/PIA/DPIA theo điều kiện. | R về use case | R về dữ liệu | **A/R** chuyên môn | R/C an toàn | C | C |
| Thiết kế field minimization/tenant/recipient scope. | C | **A** nhu cầu | C | C | **R** | C |
| Mã hóa/KMS/key custody/JIT/audit. | I | C | C | **A/R** kiểm soát | **R** triển khai | R/C cam kết vendor |
| Kiểm tra subprocessor/onward transfer/region. | I | C | **A/R** đánh giá nghĩa vụ | C | C | **R** thu thập facts |
| Điều kiện phát hành và chặn luồng chưa đạt. | **A** readiness sản phẩm | C | C hoặc thẩm quyền bắt buộc | C hoặc thẩm quyền an toàn | **R** gate | I |
| Kiểm thử runtime data flow/SDK/export. | C | C | C | R/C | **A/R** | R/C |
| Rights, retention, backup và offboarding. | C | **A** dữ liệu | C | C | **R** | R phối hợp vendor |
| Sự cố/luật thay đổi và đánh giá lại. | C | C | **A/R** về nghĩa vụ theo phân công | **A/R** sự cố an toàn | R cô lập | R liên lạc vendor |

**Một hoạt động lớn có thể cần tách nhỏ để có một A rõ**. Không nên để đội kỹ thuật tự kết luận cơ chế chuyển hợp lệ chỉ vì họ cầm credential. Đồng thời một approval nội bộ **không thể hợp pháp hóa luồng bị cấm hoặc chưa đáp ứng điều kiện bắt buộc**.

## 37. Bộ kiểm thử điều khoản và biện pháp bảo vệ

Test cần chia **pháp lý/quản trị, kỹ thuật, vận hành và vòng đời**. Dùng dữ liệu giả/tổng hợp khi có thể; hạn chế đưa dữ liệu cá nhân thật vào công cụ kiểm thử vendor chưa được đánh giá.

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **CB-01** | Luồng chưa có pháp nhân nguồn/nhận hoặc hoạt động rõ. | Đánh dấu thiếu facts, không tự duyệt cơ chế. |
| **CB-02** | Dùng tên `SCC` nhưng chưa xác định module/roles. | Review đúng cơ chế/phiên bản/pháp nhân trước bật. |
| **CB-03** | Mẫu hợp đồng đã ký nhưng annex “all data”. | Yêu cầu scope/trường/mục đích rõ, kiểm soát thực tế. |
| **CB-04** | Adequacy được viện dẫn cho recipient ngoài phạm vi. | Không áp dụng tự động; xác minh quyết định/điều kiện. |
| **CB-05** | Dựa vào consent chung để chuyển hàng loạt mọi event. | Không tự hợp lệ; xem luật và mục đích/điều kiện cụ thể. |
| **CB-06** | Vendor mới xuất hiện trong chuỗi subprocessor. | Trigger onward transfer/role/location/contract review. |
| **CB-07** | Dữ liệu lưu nội địa, vendor support nước ngoài truy cập. | Remote access được đánh giá theo facts/luật. |
| **CB-08** | TLS hoạt động nhưng request body có full learner profile. | Field allowlist giảm dữ liệu; TLS không miễn review. |
| **CB-09** | Vendor lưu mã hóa nhưng có toàn bộ khóa giải mã. | Kết luận safeguards nêu đúng khả năng đọc bản rõ. |
| **CB-10** | Chỉ có recipient ciphertext, key tách khỏi vendor. | Kiểm chứng kiến trúc, metadata, onward/luật và use case. |
| **CB-11** | Pseudonymized dataset có ID ổn định nối email tại vendor. | Không tự gọi anonymous; đánh giá linkability. |
| **CB-12** | B2B report chứa lịch sử khóa B2C tự mua. | Chặn bằng tenant/program/field controls. |
| **CB-13** | Endpoint AI nhận ticket Support nhạy cảm. | Review mục đích, người nhận và minimization; không tự gửi. |
| **CB-14** | Vendor đổi nơi lưu log/backup. | Location/transfer/contract/TIA được đánh giá lại khi cần. |
| **CB-15** | Thêm remote feature flag bật analytics. | Runtime drift monitor và review mục đích/recipient. |
| **CB-16** | Vendor support có `READ_ALL` và token dài hạn. | JIT/least privilege, revoke và audit. |
| **CB-17** | Đăng nhập hợp lệ nhưng service account gửi dữ liệu sai mục đích. | Purpose gate và nguồn quyền tin cậy ngăn xử lý. |
| **CB-18** | Export CSV tạo file có nhiều trường ngoài allowlist. | Export scope/permission riêng, ngăn tiết lộ thừa. |
| **CB-19** | Vendor log ghi request body có token/email. | Data minimization/log protection, xử lý bản sao. |
| **CB-20** | Kéo dài retention mà không thông báo Owner. | Trigger contract/data lifecycle review. |
| **CB-21** | Người dùng yêu cầu sửa; vendor report còn trạng thái cũ. | End-to-end correction/rights workflow được xác minh. |
| **CB-22** | Vendor delete API trả OK nhưng backup chưa được xử lý. | Trả trạng thái đúng, ngoại lệ và lịch xử lý rõ. |
| **CB-23** | Nhận yêu cầu cung cấp từ cơ quan nước ngoài. | Xác minh/thẩm quyền, legal review, ghi bằng chứng phù hợp. |
| **CB-24** | Vendor có incident nhưng chỉ báo “technical issue”. | Incident obligations, contacts, facts và escalation hoạt động. |
| **CB-25** | Lộ quyền service token sau migration. | Thu hồi credentials/session, cô lập và điều tra. |
| **CB-26** | SCC/contract scope còn, luật hoặc cơ chế liên quan thay đổi. | Reassessment, không giữ approval vô điều kiện. |
| **CB-27** | Thiếu đánh giá rủi ro bắt buộc nhưng release gắn label “low”. | Gate chặn đến khi điều kiện được xác nhận. |
| **CB-28** | Vendor báo thêm subprocessor nhưng không nêu dữ liệu hay vùng. | `FACTS_REQUESTED`, không tự APPROVED. |
| **CB-29** | Dừng vendor nhưng log/queue/test copy chưa xử lý. | Exit workflow và bằng chứng chính xác. |
| **CB-30** | Test API pass nhưng vendor backend đổi recipient. | Contract/vendor monitoring và runtime fact review, không tuyên bố coverage tuyệt đối. |
| **CB-31** | Nhóm Analytics chỉ cần aggregate, nhưng gửi raw per-user events. | Yêu cầu giảm dữ liệu/đổi kiến trúc khi đủ mục đích. |
| **CB-32** | Access review thấy key custodian đồng thời đọc toàn bộ dữ liệu. | Rà soát tách quyền giải mã và truy cập. |
| **CB-33** | User rút lựa chọn mà SDK/queue tiếp tục truyền theo hoạt động phụ thuộc lựa chọn ấy. | Gate/propagation được kiểm chứng theo điều kiện áp dụng. |
| **CB-34** | Dữ liệu được gửi sang điểm đến khác nhưng transfer register không đổi. | Drift detection cập nhật, incident review nếu ngoài phạm vi. |
| **CB-35** | Privacy notice mô tả không chia sẻ nhưng tích hợp gửi field mới. | Sửa luồng và thông tin minh bạch, đánh giá ảnh hưởng đã xảy ra. |
| **CB-36** | Đội vận hành không có quyền tạm dừng egress khi cần. | Có kill switch/escalation được thử an toàn. |

### Cách kiểm chứng không làm tăng rủi ro

- Test giả lập **B2C + B2B cùng email** để phát hiện sai scope.
- Sử dụng **synthetic identifiers, test tenants và server-mocked recipients**, hạn chế log raw payload.
- Kiểm tra **trước và sau** nâng phiên bản SDK/API, cấu hình vùng và hợp đồng.
- Xác nhận **đường phụ**: worker, queue, DLQ, backup, log, webhook, export và AI datasets.
- Phân biệt **test chứng minh behavior của app** với **bằng chứng vendor về backend**, không tự tuyên bố toàn bộ chuỗi đã được kiểm toán.
- Khi test lỗi, xác định **dữ liệu, người bị ảnh hưởng, recipient, điều kiện thiếu, biện pháp và Owner**, thay vì chỉ ghi FAILED.

## 38. Chỉ số đo hiệu lực bảo vệ chuyển dữ liệu

Mục tiêu không phải “ít chuyển dữ liệu nhất bằng mọi giá” nếu hoạt động hợp lệ phục vụ quyền và nhu cầu của cá nhân. Cần đo **phạm vi đã biết, kiểm soát có hiệu lực và các sai lệch đã xử lý**.

| Chỉ số | Tín hiệu có ích | Điều không nên suy diễn |
|---|---|---|
| Tỷ lệ luồng có transfer register và Owner. | Phát hiện luồng chưa quản trị. | Có registry không có nghĩa đã hợp pháp. |
| Số luồng còn `PENDING_LEGAL_REVIEW` khi sắp release. | Chỉ ra điều kiện cần ưu tiên xử lý. | Không được ép đổi trạng thái để đẹp KPI. |
| Số data field ngoài allowlist khi truyền. | Phát hiện dữ liệu thừa. | Một field nhạy cảm có thể đáng lo hơn 100 field nhỏ. |
| Số subprocessor/region chưa được xác minh. | Kiểm soát onward/transfer chain. | Nhiều bên phụ không tự bằng vi phạm; phụ thuộc rủi ro/điều kiện. |
| Chênh lệch contract với runtime. | Phát hiện controls trên giấy không chạy. | Một test endpoint không chứng minh vendor backend. |
| Tỷ lệ JIT/vendor access được thu hồi đúng. | Giảm quyền kéo dài. | JIT không giải quyết purpose hoặc transfer mechanism. |
| Luồng có key custody được đánh giá. | Hiểu ai có thể đọc bản rõ. | BYOK không tự bảo đảm bên nhận không giải mã. |
| DSAR còn chờ trong chuỗi vendor. | Đo khả năng hỗ trợ quyền. | Ticket “closed” không chứng minh mọi nơi đã xóa. |
| Audit/incident tabletop có findings được xử lý. | Kiểm tra hợp tác thực tế. | Không có incident reported không chứng minh an toàn. |
| Offboarding có chứng cứ xử lý dữ liệu. | Giảm bản sao tồn dư. | Ngừng hợp đồng không phải bằng chứng xóa. |
| Trigger pháp lý/vendor được rà soát đúng quy trình. | Kiểm soát tính thay đổi của safeguard. | Không có trigger trong tháng không nghĩa luật không đổi. |
| Tỷ lệ transfer bị ngừng/thiết kế lại khi không đủ điều kiện. | Quy trình có khả năng nói “không” với rủi ro không phù hợp. | Không nên thưởng cho số lượng chặn nếu thiếu đánh giá tình huống. |

**Audit về nhân viên/vendor support có thể là xử lý dữ liệu cá nhân**. Giám sát cần mục đích, quyền, thông báo/điều kiện theo luật và retention phù hợp; không biến access monitoring thành theo dõi lao động vô hạn.

## 39. Những hiểu lầm cần loại bỏ

1. **“Có TLS là đủ chuyển dữ liệu xuyên biên giới.”** TLS bảo vệ kênh truyền, không tạo cơ chế luật.
2. **“Ký NDA đồng nghĩa SCC hợp lệ.”** NDA có chức năng khác; cần cơ chế theo luật áp dụng.
3. **“Mọi quốc gia đều công nhận cùng một SCC.”** Không có cơ chế chung phổ quát.
4. **“SCC ký rồi không bao giờ cần xem lại.”** Vai trò, phụ lục, luật, data flow và biện pháp có thể đổi.
5. **“Adequacy áp dụng cho mọi bên nhận và hoạt động.”** Phải xem phạm vi và quyết định còn hiệu lực.
6. **“BCR là bất kỳ nội quy toàn cầu của tập đoàn.”** Cần điều kiện/phạm vi của cơ chế liên quan.
7. **“Ngoại lệ/consent là đường mặc định cho mọi transfer lặp lại.”** Có điều kiện và giới hạn luật cụ thể.
8. **“Nếu người dùng bấm đồng ý thì không cần kiểm soát khác.”** Vẫn phải đáp ứng mục đích, bảo mật, quyền và nghĩa vụ liên quan.
9. **“Data center ở Việt Nam nên không có cross-border processing.”** Có thể có remote access, SDK, log, backup.
10. **“Remote access chắc chắn giống nhau trong mọi luật.”** Cần định nghĩa và facts theo từng chế độ.
11. **“Vendor chỉ là processor nên không phải recipient cần xem.”** Vai trò/điều kiện chia sẻ phải xét theo hoạt động và luật.
12. **“Vendor có chứng nhận nên có thể nhận full database.”** Chứng nhận không thay minimization.
13. **“Đã mã hóa at rest thì bên nhận không thể đọc.”** Ứng dụng/vendor có thể giải mã.
14. **“BYOK luôn nghĩa là nhà cung cấp không có quyền giải mã.”** Cần kiểm tra kiến trúc thực.
15. **“Pseudonymized là anonymous.”** Có thể tái liên kết danh tính.
16. **“Aggregate luôn không thể suy ra cá nhân.”** Nhóm nhỏ và bộ lọc có thể tái nhận diện.
17. **“Một approval vendor bao trùm tất cả mục đích và sản phẩm.”** Mỗi luồng cần scope phù hợp.
18. **“Cùng email thì được gộp dữ liệu B2B/B2C.”** Có thể tiết lộ sai người nhận.
19. **“Email vendor cần lịch sử điểm thi để gửi thư.”** Thường phải chứng minh từng field là cần.
20. **“Có điều khoản phụ xử lý nhưng không cần biết họ ở đâu.”** Đường recipient/region có thể ảnh hưởng điều kiện.
21. **“Subprocessor nào cũng đòi người học đồng ý riêng.”** Nghĩa vụ thực tế tùy luật/hợp đồng.
22. **“Government access không ảnh hưởng hiệu lực safeguards.”** Có thể là một phần quan trọng của đánh giá.
23. **“Có luật yêu cầu dữ liệu thì vendor không thể làm gì.”** Cần xem khả năng xác minh, phản đối/thông báo và biện pháp theo luật.
24. **“Có contract là không cần kiểm thử payload.”** Hợp đồng và thực thi phải khớp.
25. **“API response 200 nghĩa là quyền cá nhân đã được xử lý mọi nơi.”** Bản sao/backup/downstream cần đối soát.
26. **“Role read-only của vendor an toàn tuyệt đối.”** Đọc thừa dữ liệu vẫn gây hại.
27. **“JIT cho phép dùng dữ liệu cho bất kỳ mục đích.”** Quyền kỹ thuật không thay lawful processing.
28. **“Khi incident xảy ra mới nghĩ tới liên hệ nhà cung cấp.”** Cần đầu mối/hợp đồng và diễn tập trước.
29. **“Dừng truyền là tự xóa dữ liệu đã gửi.”** Cần xử lý bản sao tồn dư.
30. **“Ngừng trả phí vendor tức đã offboard dữ liệu.”** Không phải bằng chứng.
31. **“Tất cả dữ liệu ra nước ngoài đều bất hợp pháp.”** Phụ thuộc luật/điều kiện; tránh kết luận cực đoan.
32. **“Chỉ cần có data processing agreement là được chuyển theo bất kỳ luật nào.”** Cơ chế/điều kiện chuyển có thể khác.
33. **“Một luật áp dụng cho mọi chủ thể LearnHub.”** Có thể nhiều luật/vai trò/nguồn xử lý; cần xác định thực tế.
34. **“Tự nêu thời hạn pháp lý từ blog cũ là đủ.”** Phải xác minh nguồn có thẩm quyền và hiệu lực hiện tại.
35. **“Không có khiếu nại nghĩa là không có disclosure sai.”** Cá nhân có thể không biết dữ liệu đã chuyển.
36. **“Không có file export nên không chuyển.”** API, SDK, remote support và logs vẫn có thể truyền.
37. **“PIA/DPIA là mẫu điểm số nên có thể cho PASS tự động.”** Điều kiện và tác hại phải đánh giá thực chất.
38. **“Điều khoản ấn tượng hơn kỹ thuật là đủ.”** Cả hợp đồng, kiến trúc và bằng chứng phải tương thích.
39. **“Nếu chưa đủ safeguards thì vẫn triển khai và review sau.”** Có điều kiện phải đạt trước luồng; cân nhắc chặn/đổi thiết kế.
40. **“Thay vendor không ảnh hưởng hợp đồng chuyển.”** Pháp nhân, vùng, recipient, role và quyền có thể thay.

## 40. Bài tập tình huống có lời giải

### Bài 1 — TLS và NDA

**Tình huống:** nhóm tích hợp chọn vendor nước ngoài, đã có TLS và NDA nhưng chưa đánh giá dữ liệu hoặc cơ chế luật.

**Lời giải gợi ý:** TLS/NDA giải quyết **một phần biện pháp**, không chứng minh điều kiện chuyển. Lập facts, purpose, người nhận, vai trò, luật áp dụng, cơ chế/chứng cứ và giảm trường trước release.

### Bài 2 — Dùng SCC sai phạm vi

**Tình huống:** công ty ký một phụ lục SCC theo một luồng trước, sau đó gửi toàn bộ dữ liệu Support cho AI vendor khác.

**Lời giải gợi ý:** Cần xác định **pháp nhân mới, vai trò/module, dữ liệu/mục đích/recipient và cơ chế phù hợp**. Không tái sử dụng approval của vendor cũ. AI processing cần review mục đích/tác hại riêng.

### Bài 3 — Data ở trong nước, support ở nước khác

**Tình huống:** đội hỗ trợ từ xa mở dashboard chứa email và điểm chi tiết dù DB nội địa.

**Lời giải gợi ý:** Phải đánh giá **remote access facts theo luật**, quyền/recipient, data minimization, JIT, copy/screenshot, kênh và thời hạn. Ưu tiên diagnostic view ít định danh.

### Bài 4 — BYOK có đủ không?

**Tình huống:** vendor khẳng định “không thể đọc dữ liệu” vì dùng BYOK, nhưng dịch vụ có API trả hồ sơ bản rõ cho support.

**Lời giải gợi ý:** Xem **ai có thể yêu cầu giải mã** và nơi dữ liệu bản rõ hiện diện. Tên thương mại BYOK không chứng minh chỉ bên gửi giữ quyền. Kiểm tra KMS, service roles, log, backup và vendor support.

### Bài 5 — Thêm subprocessor ở nơi khác

**Tình huống:** email vendor thêm đơn vị xử lý log chứa IP tại nước khác và chỉ thông báo chung.

**Lời giải gợi ý:** Yêu cầu facts về pháp nhân, dữ liệu, vùng, retention, quyền và cơ chế onward transfer; kiểm tra điều kiện hợp đồng/luật và chặn luồng mới nếu thiếu điều kiện bắt buộc.

### Bài 6 — Tập dữ liệu pseudonymized

**Tình huống:** Data gửi stable ID, timestamp giây, khóa học hiếm và vị trí chi tiết; không có tên/email.

**Lời giải gợi ý:** Có thể **tái nhận diện qua linkage**. Giảm độ chính xác, tách mapping, tổng hợp khi đủ; không tự coi là anonymous hoặc miễn transfer review.

### Bài 7 — Dữ liệu AI cho HR

**Tình huống:** LearnHub đề xuất gửi điểm nguy cơ bỏ khóa của nhân viên sang quản lý doanh nghiệp ở nước khác.

**Lời giải gợi ý:** Mục đích/recipient khác, dữ liệu suy luận có tác hại. Cần căn cứ/điều kiện, role, khả năng sai, quyền và đánh giá tác động/transfer theo luật; không dùng approval báo cáo completion để tự thêm điểm AI.

### Bài 8 — Vendor từ chối xóa log

**Tình huống:** người học yêu cầu xóa theo điều kiện hợp lệ, nhưng vendor nói log giữ vô thời hạn.

**Lời giải gợi ý:** Kiểm tra **mục đích/ngoại lệ giữ hợp lệ, hợp đồng, phạm vi log, nhu cầu minimization** và phương án thay thế; không tuyên bố hoàn tất hoặc chấp nhận giữ vô thời hạn mà thiếu căn cứ.

### Bài 9 — Yêu cầu từ cơ quan nước nhận

**Tình huống:** vendor báo nhận yêu cầu cung cấp dữ liệu người học từ một cơ quan nước ngoài.

**Lời giải gợi ý:** Chuyển Legal/Privacy, xác minh pháp lý/thẩm quyền, phạm vi, khả năng phản đối/thông báo trong giới hạn luật và liên hệ cơ chế transfer đang dùng; không tự hứa “không cung cấp trong mọi trường hợp”.

### Bài 10 — Hết hạn quyết định/đổi luật liên quan

**Tình huống:** hợp đồng vẫn chạy nhưng cơ chế/điều kiện pháp lý dựa trên một trạng thái cũ cần đánh giá lại.

**Lời giải gợi ý:** Kích hoạt legal reassessment, xem các chuyển đang hoạt động, liệu phải tạm dừng/đổi cơ chế, cập nhật safeguard/contract và dữ liệu tồn dư; không giữ status APPROVED vô hạn.

### Bài 11 — Vendor cũ còn backup

**Tình huống:** chuyển sang vendor mới, khóa API cũ đã hủy nhưng dữ liệu còn trong snapshot backup tại vendor cũ.

**Lời giải gợi ý:** Offboarding chưa kết thúc về dữ liệu. Xem thời hạn/ngoại lệ hợp lệ, hạn chế quyền/khả năng restore, lịch xử lý, vendor confirmation và quyền của chủ thể khi liên quan.

### Bài 12 — Phát hành tính năng dù TIA còn mở

**Tình huống:** Product muốn bật analytics xuyên biên giới theo ngày ra mắt, nhưng còn thiếu thông tin về quyền vendor giải mã và subprocessor.

**Lời giải gợi ý:** Không đổi `PENDING` thành approved vì lịch. Có thể giảm/không gửi dữ liệu, dùng tổng hợp nội địa, thay recipient hoặc chặn feature; mở luồng chỉ khi điều kiện áp dụng và safeguards đã đáp ứng.

### Bài 13 — Cross-border transfer từ Việt Nam

**Tình huống:** một nhóm dùng mẫu SCC từ tài liệu châu Âu làm bằng chứng duy nhất cho luồng phát sinh tại Việt Nam.

**Lời giải gợi ý:** Không tự suy SCC giải quyết nghĩa vụ Việt Nam. Xác định luật Việt Nam **đang áp dụng cho hoạt động**, chủ thể, vai trò, dữ liệu và nghĩa vụ hồ sơ/đánh giá/thông báo hoặc điều kiện khác nếu có; đồng thời đánh giá các chế độ luật khác khi có liên quan. Chỉ cơ chế được luật phù hợp công nhận mới đáp ứng phần pháp lý tương ứng.

### Bài 14 — Mã hóa phía nguồn và metadata

**Tình huống:** Vendor không có khóa giải mã nội dung nhưng nhận email, IP, thời điểm và độ dài yêu cầu gắn một người.

**Lời giải gợi ý:** Mã hóa nội dung có thể có giá trị, nhưng **metadata vẫn có thể là dữ liệu cá nhân**. Cần giảm metadata, purpose/recipient/retention và xem pháp luật/transfer thích hợp.

## 41. Checklist trước khi chuyển hoặc tiếp tục xử lý xuyên biên giới

- [ ] **Luồng cụ thể:** đã tách từng processing activity/recipient khỏi tên vendor chung?
- [ ] **Facts đầy đủ:** source, recipient, country/region, remote access, log, backup, onward chain?
- [ ] **Chủ thể:** B2C, B2B, nhân viên, trẻ em/nhóm có bảo vệ tăng cường khi liên quan?
- [ ] **Dữ liệu:** trường, định danh, điểm AI, độ nhạy, dữ liệu dẫn xuất và tính liên kết?
- [ ] **Purpose:** có mục đích xác định và đủ cần thiết; không tự tái sử dụng?
- [ ] **Luật áp dụng:** luật nguồn/đích, định nghĩa transfer và điều kiện đang có hiệu lực đã xác minh?
- [ ] **Cơ chế:** adequacy/SCC/BCR/cơ chế khác/ngoại lệ được dùng **đúng phạm vi** nếu áp dụng?
- [ ] **Không suy cơ chế chung:** không coi SCC châu Âu là đáp án tự động cho mọi luồng Việt Nam?
- [ ] **Vai trò pháp lý:** controller/processor/recipient và pháp nhân đã được đánh giá theo hoạt động?
- [ ] **Hợp đồng:** phiên bản, module/phụ lục, dữ liệu, mục đích, chỉ dẫn và giới hạn tái sử dụng rõ?
- [ ] **Onward transfers:** subprocessor, vùng, vai trò, thông báo/chấp thuận/phản đối phù hợp?
- [ ] **TIA/PIA/DPIA:** đã đánh giá khi luật/bối cảnh yêu cầu, không chỉ điểm số?
- [ ] **Luật nơi nhận:** khả năng tiếp cận dữ liệu, tính khả thi của điều khoản và biện pháp bổ sung khi cần?
- [ ] **Giảm dữ liệu:** có thể không chuyển, gửi aggregate/status hoặc giảm định danh?
- [ ] **Field allowlist:** API/SDK, log, webhook, queue và CSV chỉ gửi dữ liệu được phép?
- [ ] **B2B/B2C:** tenant/program/subject scope không làm lộ khóa cá nhân cho doanh nghiệp?
- [ ] **Mã hóa:** biết điểm mã hóa/giải mã, ai thấy bản rõ và metadata nào còn nhận diện?
- [ ] **Key custody:** quản lý khóa/giải mã có quyền và bằng chứng; không tin nhãn BYOK mơ hồ?
- [ ] **Pseudonymization:** mapping được tách phù hợp, có xem linkage/re-identification?
- [ ] **IAM:** least privilege, JIT, key rotation, remote support scope và revocation?
- [ ] **Vendor security:** control cụ thể, báo cáo đánh giá, audit và incident readiness?
- [ ] **Rights:** truy cập/sửa/xóa/hạn chế/rút lựa chọn khi áp dụng được xử lý đến downstream?
- [ ] **Retention:** primary store, log, DLQ, cache, backup, AI embeddings, export có Owner/quy tắc?
- [ ] **Government requests:** có quy trình hợp lệ, thẩm quyền, thông báo/challenge khi luật cho phép?
- [ ] **Sự cố:** kênh liên lạc, phạm vi bằng chứng, containment và nghĩa vụ thông báo theo luật?
- [ ] **Exit/suspension:** có khả năng dừng transfer, thay vendor và xử lý bản sao cũ?
- [ ] **Release gate:** chưa có điều kiện bắt buộc thì không bật luồng, kể cả remote feature flag?
- [ ] **Kiểm thử:** negative tests sai tenant, dư field, wrong recipient, SDK upgrade và log data?
- [ ] **Runtime evidence:** hợp đồng/baseline khớp dữ liệu thực gửi và nhận?
- [ ] **Version/trigger:** đổi luật, nơi, vendor, mục đích, AI, key custody hoặc retention buộc review lại?
- [ ] **Owner/RACI:** người chịu trách nhiệm luật, data, Security, Integration, Procurement và vendor rõ?
- [ ] **Bằng chứng:** trạng thái chính xác, ký/duyệt có scope, không ghi raw dữ liệu cá nhân thừa?
- [ ] **Người học:** thông báo và quyền liên quan khớp thực tế chứ không chỉ tài liệu?
- [ ] **Không overclaim:** không khẳng định “đã tuân thủ mọi luật” chỉ vì ký một thỏa thuận và bật TLS?

## 42. Tóm tắt và ghi nhớ

**Điều khoản và biện pháp bảo vệ trong chuyển dữ liệu xuyên biên giới** phải hoạt động đồng thời trên ba lớp:

**(1) Cơ chế và điều kiện pháp lý phù hợp với đúng luồng và luật áp dụng → (2) Điều khoản/hợp đồng ràng buộc mục đích, bên nhận, chuyển tiếp, quyền và trách nhiệm → (3) Biện pháp kỹ thuật/tổ chức được kiểm chứng: giảm dữ liệu, mã hóa và kiểm soát khóa, phân quyền, audit, retention, quyền cá nhân, sự cố và offboarding.**

Hãy dùng chuỗi quyết định: **Dữ liệu gì, của ai? → Vì mục đích nào? → Từ đâu đến ai, ở đâu, có onward transfer nào? → Luật nào, cơ chế/điều kiện nào? → Contract và đánh giá tác động nào? → Bên nhận có thể nhìn bản rõ không? → Biện pháp có thực sự giảm rủi ro? → Quyền và vòng đời bản sao ra sao? → Ai phê duyệt và bằng chứng nào? → Khi dịch vụ/luật đổi, ai rà soát lại?**

**Thông điệp cuối:** **Hợp đồng đúng không thay mã hóa và phân quyền; mã hóa tốt không thay cơ chế pháp lý; cơ chế pháp lý phù hợp cũng không cho phép thu và chia sẻ dữ liệu vô hạn.** Một luồng bảo vệ quyền riêng tư cần **đúng mục đích, đúng dữ liệu, đúng bên nhận, đúng điều kiện luật, safeguards có hiệu lực và khả năng kiểm chứng xuyên suốt vòng đời**.
