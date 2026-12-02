# Quản trị nhà cung cấp

> **Chương:** Quản trị chính sách  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — tìm hiểu bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích và giảm thu thập đến thông báo minh bạch và quyền chủ thể dữ liệu; áp dụng Privacy by Design, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.  
> **Đối tượng:** Privacy/Legal, Procurement/Vendor Management, Product, Security, Data Governance, Engineering, Operations, Compliance, Internal Audit và người phê duyệt rủi ro.  
> **Sản phẩm đầu ra:** Một quy trình quản trị nhà cung cấp có thể kiểm chứng: danh mục bên nhận dữ liệu, phân vai theo hoạt động, mức rủi ro, bằng chứng thẩm định, kiểm soát hợp đồng và kỹ thuật, cơ chế giám sát, phương án xử lý quyền và kế hoạch rời nhà cung cấp.

> **Lưu ý:** Đây là tài liệu đào tạo quản trị dữ liệu cá nhân, không phải tư vấn pháp lý. Trách nhiệm của từng bên, điều kiện xử lý, chuyển dữ liệu xuyên biên giới, thời hạn, quyền chủ thể và ngoại lệ phải được kiểm tra theo pháp luật có hiệu lực, hợp đồng và hoạt động thực tế. Ví dụ trong bài dùng tổ chức, dữ liệu và mã định danh giả lập.

## 1. Vì sao quản trị nhà cung cấp là vấn đề quyền riêng tư?

Một nền tảng học trực tuyến thuê dịch vụ gửi email, công cụ thống kê hành vi, dịch vụ lưu video và nhà cung cấp AI để đề xuất khóa học. Đội kỹ thuật có thể kiểm tra rằng các kết nối đều dùng HTTPS, tài khoản quản trị có MFA và hạ tầng đám mây đã được chứng nhận bảo mật.

Tuy nhiên, nhiều câu hỏi quan trọng vẫn chưa được trả lời:

- Nhà cung cấp **nào nhận dữ liệu cá nhân**, từ nguồn nào và cho mục đích gì?
- Công cụ phân tích có tự thu thêm ID thiết bị, URL bài học hoặc thông tin vị trí không?
- Đơn vị AI có được dùng dữ liệu đầu vào để huấn luyện sản phẩm của chính họ không?
- Một nhà cung cấp có thuê **bên xử lý phụ (subprocessor)** mà tổ chức chưa biết không?
- Nếu học viên yêu cầu xóa dữ liệu, ai gửi chỉ dẫn, ai thực hiện và ai xác minh?
- Khi thay nhà cung cấp, những bản sao, log và backup còn nằm ở đâu?
- Nếu đối tác thay đổi quốc gia xử lý hoặc mục đích sử dụng dữ liệu, ai phải đánh giá lại?

**Quản trị nhà cung cấp (vendor governance)** là tập hợp chính sách, vai trò, quyết định, hợp đồng, kiểm soát và hoạt động giám sát để bảo đảm việc chọn, sử dụng, thay đổi và chấm dứt quan hệ với các bên ngoài được thực hiện theo mục đích đã xác định, rủi ro được quản lý và trách nhiệm giải trình rõ ràng.

Nó khác với việc “có danh sách nhà cung cấp” hoặc “có hợp đồng bảo mật”. Một tổ chức chỉ thật sự quản trị được khi có thể **giải thích dữ liệu nào đi đến bên nào, tại sao, trên cơ sở nào, được bảo vệ như thế nào, dùng đến khi nào và làm thế nào biết các cam kết đã được thực hiện**.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt vendor, bên nhận, bên xử lý, bên xử lý phụ và bên kiểm soát độc lập theo hoạt động thực tế.
2. Xây một chính sách quản trị nhà cung cấp có owner, phạm vi áp dụng và quy tắc phân tầng rủi ro.
3. Thiết kế quy trình trước ký kết, thẩm định, phê duyệt, vận hành, tái đánh giá, thay đổi và offboarding.
4. Đối chiếu mục đích, dữ liệu tối thiểu, quyền chủ thể, retention, bảo mật, hợp đồng và chuyển dữ liệu.
5. Lập hồ sơ bằng chứng có thể audit, không tạo thêm kho dữ liệu cá nhân không cần thiết.
6. Xử lý các tình huống vendor có subprocessor mới, sự cố, từ chối xóa, thay đổi hoạt động hoặc ngừng dịch vụ.

## 2. Phân biệt các khái niệm và phạm vi quản trị

### 2.1. Không phải mọi vendor đều có cùng vai trò đối với dữ liệu

| Thuật ngữ | Ý nghĩa trong quản trị | Ví dụ | Câu hỏi cần làm rõ |
| --- | --- | --- | --- |
| **Nhà cung cấp (vendor/supplier)** | Một tổ chức cung cấp sản phẩm hoặc dịch vụ | Cloud, email SaaS, vận chuyển, hỗ trợ, AI | Dịch vụ có tiếp cận dữ liệu cá nhân không? |
| **Bên nhận (recipient)** | Bên được tiết lộ hoặc nhận dữ liệu theo phạm vi pháp lý áp dụng | Hãng vận chuyển nhận thông tin giao hàng | Họ nhận nhóm dữ liệu nào và dùng để làm gì? |
| **Bên kiểm soát (controller)** | Quyết định mục đích và phương tiện cốt lõi trong phạm vi luật áp dụng | Doanh nghiệp quyết định dùng dữ liệu học viên để cung cấp dịch vụ | Ai quyết định mục đích và quyền xử lý? |
| **Bên xử lý (processor)** | Xử lý thay mặt bên kiểm soát theo quan hệ/điều kiện tương ứng | SaaS gửi bản tin theo chỉ dẫn doanh nghiệp | Chỉ dẫn, DPA và cơ chế hỗ trợ quyền có gì? |
| **Bên xử lý phụ (subprocessor)** | Do processor sử dụng để thực hiện một phần xử lý được giao | Dịch vụ lưu trữ mà email SaaS sử dụng | Có được chấp thuận, ràng buộc và giám sát không? |
| **Bên kiểm soát độc lập** | Tự có mục đích và trách nhiệm đối với hoạt động xử lý riêng | Một đối tác có nghĩa vụ và hoạt động độc lập sau nhận dữ liệu | Ai phải thông tin, xử lý quyền và giữ dữ liệu? |
| **Kiểm soát chung** | Nhiều bên cùng quyết định những yếu tố thuộc phạm vi kiểm soát chung khi luật quy định | Hai bên cùng thiết kế chiến dịch dữ liệu | Phân chia trách nhiệm và đầu mối quyền như thế nào? |

**Vai trò gắn với hoạt động, không gắn cố định với tên công ty.** Một nền tảng email có thể là processor khi gửi thư theo chỉ dẫn, nhưng có thể có hoạt động riêng đối với dữ liệu quản trị tài khoản dịch vụ. Một đối tác vận chuyển không tự động là processor cho mọi xử lý chỉ vì nhận dữ liệu qua API.

### 2.2. Ba lớp quản trị cần tách

**Quản trị quan hệ:** ai mua dịch vụ, hợp đồng nào có hiệu lực, chủ sở hữu kinh doanh, chi phí, SLA và đầu mối.

**Quản trị quyền riêng tư và pháp lý:** vai trò, mục đích, loại dữ liệu, điều kiện xử lý, quyền cá nhân, chia sẻ, lưu giữ, chuyển dữ liệu, nghĩa vụ khi kết thúc.

**Quản trị bảo mật và kỹ thuật:** quyền truy cập, API, mã hóa, log, backup, IAM, xử lý sự cố và bằng chứng thực thi.

Cả ba lớp phải kết nối qua một **vendor record** và một quy trình thay đổi. Không để Procurement có hợp đồng mới mà Security không biết endpoint; hoặc Data có pipeline mới mà Privacy không biết dữ liệu đang được chia sẻ.

## 3. Chính sách quản trị nhà cung cấp phải quy định điều gì?

Một chính sách tổ chức nên xác định rõ:

| Thành phần chính sách | Nội dung tối thiểu cần viết |
| --- | --- |
| **Mục tiêu** | Bảo vệ dữ liệu cá nhân và quyền chủ thể khi làm việc với bên ngoài |
| **Phạm vi** | Nhà cung cấp mới/hiện hữu, SaaS, API, SDK, cloud, AI, hỗ trợ thủ công, bên xử lý phụ |
| **Định nghĩa** | Vai trò, dữ liệu cá nhân, bên nhận, subprocessor, hoạt động xử lý |
| **Nguyên tắc** | Mục đích cụ thể, dữ liệu tối thiểu, quyền hạn nhỏ nhất, trách nhiệm giải trình |
| **Owner** | Business Owner, Privacy/Legal, Security, Procurement, Data Owner, Vendor Manager |
| **Phân tầng rủi ro** | Tiêu chí đánh giá mức tác động và cách xác minh |
| **Điều kiện trước khi dùng** | Hồ sơ thẩm định, phê duyệt, hợp đồng phù hợp, data map, cấu hình |
| **Yêu cầu hợp đồng** | Vai trò, phạm vi, chỉ dẫn, bảo mật, sự cố, quyền chủ thể, retention, trả/xóa, subprocessor |
| **Giám sát** | Định kỳ và theo sự kiện, chỉ số, xử lý sai lệch, audit |
| **Thay đổi** | Trigger review khi thêm field, SDK, mục đích, địa điểm, subprocessor, model |
| **Ngoại lệ** | Ai có quyền chấp nhận rủi ro, điều kiện bù trừ, hết hạn và kiểm tra |
| **Offboarding** | Thu hồi quyền, chuyển/trả dữ liệu, xóa, backup và bằng chứng |
| **Lưu bằng chứng** | Loại hồ sơ, phân quyền, retention riêng, không chép dữ liệu thô |

### Policy, standard, procedure và evidence khác nhau thế nào?

| Tầng | Vai trò | Ví dụ |
| --- | --- | --- |
| **Policy** | Quy tắc và trách nhiệm cấp tổ chức | “Dữ liệu cá nhân không được chuyển tới vendor mới trước đánh giá và phê duyệt phù hợp.” |
| **Standard** | Yêu cầu kiểm soát tối thiểu có thể đo | “Mọi API xuất dữ liệu phải ràng buộc tenant/recipient và có danh mục field được duyệt.” |
| **Procedure / Runbook** | Các bước, owner, biểu mẫu, mốc thời gian | Luồng đăng ký vendor, kiểm tra DPIA, escalation |
| **Evidence / Record** | Dấu vết thực hiện cụ thể | Data flow, kết quả test, hợp đồng, quyết định, xác nhận vendor |

**Bài học:** Một chính sách tốt nhưng không có quy trình thực hiện là lời hứa chưa kiểm chứng. Một API được mã hóa nhưng không có chính sách về bên nhận và mục đích cũng không đủ để quản trị quyền riêng tư.

## 4. Nguyên tắc cốt lõi áp dụng cho mọi nhà cung cấp

1. **Có mục đích trước khi chia sẻ:** không chọn công cụ rồi mới tìm cách hợp thức hóa dữ liệu đã gửi.
2. **Tối thiểu hóa:** chỉ truyền trường, độ chính xác và số lượng cần cho nhiệm vụ được duyệt.
3. **Phân vai đúng thực tế:** không gắn nhãn processor để né trách nhiệm của bên kiểm soát độc lập.
4. **Kiểm soát bên nhận:** biết ai tiếp cận dữ liệu, kể cả hỗ trợ từ xa và subprocessor.
5. **Đánh giá dựa trên rủi ro:** không dùng một bảng hỏi 200 câu giống nhau cho mọi loại vendor.
6. **Bảo vệ theo thiết kế và mặc định:** chặn SDK/export khi thiếu điều kiện, quyền nhỏ nhất, dữ liệu thử tối thiểu.
7. **Có thể thực thi quyền:** biết cách tìm, truy cập, sửa, hạn chế, xóa hoặc trả dữ liệu trong phạm vi luật áp dụng.
8. **Có thời hạn và đường kết thúc:** kết thúc mục đích/hợp đồng phải có phương án retention, trả/xóa và bản sao.
9. **Giám sát thực tế:** không chỉ xem brochure, chứng chỉ hoặc trạng thái ticket.
10. **Định kỳ xem lại:** mục đích, dòng dữ liệu, nhà cung cấp và pháp luật có thể đổi.
11. **Bằng chứng được bảo vệ:** audit và vendor register không trở thành kho sao chép PII mới.
12. **Phân quyền quyết định:** Business Owner chấp nhận nhu cầu, Privacy đánh giá điều kiện, Security đánh giá kiểm soát, người có thẩm quyền quyết định rủi ro còn lại.

## 5. Vòng đời quản trị nhà cung cấp

Quản trị không chấm dứt sau khi mua bản quyền phần mềm.

~~~mermaid
flowchart TD
    A["Nhu cầu kinh doanh<br/>và mục đích"] --> B["Sàng lọc dữ liệu,<br/>bên nhận và rủi ro"]
    B --> C["Due diligence<br/>Privacy + Security + Legal"]
    C --> D{"Được duyệt theo<br/>phạm vi cụ thể?"}
    D -->|"Chưa"| E["Sửa thiết kế, giảm dữ liệu,<br/>bổ sung chứng cứ hoặc từ chối"]
    E --> C
    D -->|"Có"| F["Hợp đồng / DPA / SLA<br/>và kiểm soát tích hợp"]
    F --> G["Đưa vào vận hành<br/>và ghi vendor register"]
    G --> H["Giám sát, đánh giá lại,<br/>DSAR và incident"]
    H --> I{"Có thay đổi hoặc<br/>rủi ro mới?"}
    I -->|"Có"| C
    I -->|"Không"| J["Tiếp tục có kiểm soát"]
    J --> H
    H --> K["Offboarding:<br/>trả, xóa, thu hồi, xác minh"]
~~~

| Giai đoạn | Câu hỏi đầu ra |
| --- | --- |
| 1. Đề xuất | Vendor giải quyết nhu cầu nào, có phương án ít dữ liệu hơn không? |
| 2. Sàng lọc | Có dữ liệu cá nhân, loại dữ liệu nhạy cảm, trẻ em hoặc ảnh hưởng nhiều chủ thể không? |
| 3. Thẩm định | Vai trò, nơi xử lý, subprocessor, bảo mật, quyền và lịch sử vấn đề thế nào? |
| 4. Quyết định | Ai phê duyệt, điều kiện triển khai và rủi ro còn lại là gì? |
| 5. Ký kết | Hợp đồng/DPA và quyền kiểm tra có phản ánh hoạt động thật không? |
| 6. Tích hợp | Field, purpose, recipient, quyền, log, SDK, API có đúng scope không? |
| 7. Vận hành | Có cảnh báo, thay đổi, yêu cầu quyền, sự cố hoặc dữ liệu phát sinh mới không? |
| 8. Tái đánh giá | Những rủi ro nào thay đổi đủ để kiểm tra lại? |
| 9. Kết thúc | Dữ liệu nào phải trả/xóa/giữ hợp lệ, kể cả bản sao và subprocessor? |

**Không được bỏ qua giai đoạn đầu chỉ vì vendor có sẵn trong công ty.** Một vendor đã được duyệt cho email giao dịch không tự được duyệt để phân tích hành vi sức khỏe, định vị hoặc huấn luyện mô hình AI.

## 6. Bước đề xuất: mô tả nhu cầu trước khi cung cấp dữ liệu

Business Owner phải nêu kết quả cần đạt, các lựa chọn thay thế và dữ liệu tối thiểu dự kiến. Product/Data Owner cùng Privacy/Legal xác định các nhóm chủ thể và điều kiện, còn Security đánh giá rủi ro luồng dữ liệu.

### Mẫu thông tin đăng ký nhu cầu

| Thuộc tính | Ví dụ trong EdTech | Cần được xác minh |
| --- | --- | --- |
| Nhu cầu | Gửi thông báo về lịch học | Vì sao không dùng hệ thống nội bộ hoặc ít dữ liệu hơn? |
| Mục đích | Gửi thông báo khóa học đã đăng ký | Có tách quảng cáo khỏi thông báo giao dịch không? |
| Nhóm chủ thể | Học viên đã đăng ký | Có trẻ em/người giám hộ/người được nhắc đến không? |
| Dữ liệu | Email, mã lớp, ngôn ngữ | Có thật sự cần họ tên, ngày sinh, điểm hay địa chỉ không? |
| Bên nhận | Dịch vụ gửi email A | Có subprocessor hoặc xử lý mục đích riêng không? |
| Tần suất | Theo sự kiện đã được phê duyệt | Có queue/batch giữ dữ liệu lâu hơn dự kiến không? |
| Kết quả trả về | Trạng thái gửi và mã lỗi | Có tự gửi metadata chứa ID người dùng khác không? |
| Lưu giữ | Theo hợp đồng và retention được duyệt | Dữ liệu ở log, bounce list, backup tồn tại thế nào? |

### Kiểm tra phương án ít dữ liệu hơn

Một nhà gửi email có thể chỉ cần địa chỉ gửi và nội dung thông điệp. Nếu công cụ đề nghị đồng bộ **toàn bộ profile học viên**, hãy yêu cầu giải thích từng field và kiểm tra cấu hình đồng bộ chọn lọc. Khả năng vendor nhận được 50 trường không có nghĩa tổ chức phải gửi cả 50.

### Điều kiện không triển khai

Nếu chưa xác định được bên nhận thực tế, mục đích, quyền đối với dữ liệu hoặc nơi dữ liệu sẽ đến, không được đưa dữ liệu cá nhân thật vào môi trường thử chỉ để “kiểm tra xem vendor hoạt động thế nào”. Sử dụng dữ liệu giả lập và chuyển những điểm chưa rõ sang người có thẩm quyền.

## 7. Vendor register: một nguồn tham chiếu để quản trị

Một **danh mục nhà cung cấp** hữu ích cần liên kết business owner, hoạt động xử lý và dataset; không chỉ là bảng tên công ty, email bán hàng và ngày hết hợp đồng.

### Cấu trúc bản ghi đề xuất

| Nhóm trường | Thuộc tính | Mục đích |
| --- | --- | --- |
| Định danh | vendor_id, tên pháp nhân, dịch vụ, business owner | Truy được đúng bên và hợp đồng |
| Vai trò | activity_id, role_by_activity, trách nhiệm pháp lý | Không nhầm processor với controller độc lập |
| Mục đích | purpose_id, feature, chức năng | Giới hạn dùng đúng hoạt động đã duyệt |
| Dữ liệu | data_categories, subject_groups, inventory_refs | Nắm phạm vi dữ liệu cá nhân |
| Luồng | source, destination, recipients, access locations | Biết dữ liệu di chuyển thế nào |
| Bên xử lý phụ | subprocessor_refs, phạm vi và điều kiện | Theo dõi chuỗi bên nhận |
| Luật/quy định | jurisdiction_review, cross_border_review_ref | Gắn kết quả đánh giá có thẩm quyền |
| Hợp đồng | DPA_ref, contract_ref, term, audit_rights | Biết cam kết và điều kiện áp dụng |
| Security | security_assessment_ref, controls, gaps | Đánh giá biện pháp và bằng chứng |
| Vòng đời | retention_ref, deletion_method, offboarding_plan | Đảm bảo kết thúc có kiểm soát |
| Quyền chủ thể | DSR_channel, scope_support, response_ownership | Không bỏ sót bên nhận |
| Sự cố | incident_contact, notification_workflow | Có đường liên hệ và escalation |
| Giám sát | risk_tier, last_review, next_review, open_actions | Không quên đánh giá lại |

**Không lưu PII thô trong vendor register** khi chỉ cần metadata. Các liên kết đến hợp đồng, báo cáo và ticket cần được phân quyền phù hợp.

### Một đối tác có nhiều hoạt động

Ví dụ một nền tảng email được dùng cho **thông báo giao dịch**, **bản tin**, và **phân tích hiệu quả chiến dịch**. Đừng dùng một mục “Vendor A: approved” cho cả ba. Có thể ghi một vendor record chung nhưng tách **activity / purpose / dataset / role / approval** tương ứng; mỗi hoạt động mới cần được đánh giá theo rủi ro của nó.

## 8. Xếp tầng rủi ro và mức thẩm định

Tầng rủi ro phải dựa trên **tác động tiềm năng và mức độ xử lý thực tế**, không chỉ số tiền hợp đồng hoặc mức độ nổi tiếng của vendor.

### Các yếu tố đánh giá

| Yếu tố | Ví dụ làm tăng mức rủi ro |
| --- | --- |
| Dữ liệu | Dữ liệu nhạy cảm, trẻ em, định danh chính xác, vị trí chi tiết, lịch sử giao dịch |
| Quy mô | Số lượng chủ thể lớn, dữ liệu tập trung nhiều nguồn, cập nhật liên tục |
| Chức năng | Profiling, quyết định tự động, theo dõi liên tục, giám sát nhân viên |
| Độ sâu truy cập | Quyền admin, truy cập production, khóa giải mã, file export hàng loạt |
| Chia sẻ | Nhiều subprocessor, tự động đưa dữ liệu sang bên khác |
| Vị trí | Xử lý xuyên biên giới, nhiều quốc gia, truy cập từ xa |
| Khả năng đổi mục đích | Vendor có quyền sử dụng đầu vào cho sản phẩm khác hoặc model |
| Khả năng thực thi quyền | Không có cách xóa/trả dữ liệu hoặc tìm bản ghi theo subject |
| Khả năng phát hiện | Thiếu log, không có report, không cho kiểm tra kết quả |
| Phụ thuộc | Khó thay vendor, mất dịch vụ gây tác động lớn tới quyền chủ thể |

### Ví dụ tầng rủi ro để thiết kế quy trình

| Tầng minh họa | Loại quan hệ | Mức review tương ứng |
| --- | --- | --- |
| **Thấp** | Vendor không tiếp cận dữ liệu cá nhân hoặc chỉ có dữ liệu doanh nghiệp không nhận diện trong phạm vi đã xác minh | Sàng lọc có bằng chứng, review khi thay đổi |
| **Trung bình** | Processor xử lý thông tin liên hệ hạn chế, phạm vi rõ, không có quyền rộng | Privacy screening, security review theo bộ kiểm soát cơ bản, hợp đồng phù hợp |
| **Cao** | Có dữ liệu cá nhân quy mô lớn, truy cập production hoặc nhiều bên xử lý phụ | Thẩm định sâu, kiểm tra DPA, kiến trúc, audit, xóa/DSAR, chủ phê duyệt |
| **Rất cao** | Dữ liệu đặc biệt nhạy cảm, trẻ em, profiling/AI có tác động lớn, chuyển và chia sẻ phức tạp | Review đa chức năng, đánh giá tác động khi cần, kế hoạch giảm rủi ro và approval cấp phù hợp |

**Các tầng trên là ví dụ**, không phải thang điểm pháp lý. Tổ chức phải định nghĩa mức chịu đựng rủi ro, tiêu chí và hành động nhất quán; một vendor rủi ro cao không tự bị cấm tuyệt đối, nhưng **không được triển khai với điểm trọng yếu chưa xử lý và không có quyết định có thẩm quyền**.

### Không đánh giá bằng điểm số thuần túy

Nếu vendor thu dữ liệu trẻ em và lưu tại nhiều nơi mà không có khả năng xác định subprocessor, việc đạt 90/100 câu hỏi bảo mật có thể vẫn không giải quyết vấn đề. Cần kết hợp thang điểm với **red flags/gates** như mục đích không rõ, thiếu quyền quản trị, cấm dữ liệu mà vendor không tuân thủ, hoặc không đáp ứng điều kiện theo luật áp dụng.

## 9. Due diligence quyền riêng tư và bảo mật

Thẩm định vendor phải tìm **bằng chứng phù hợp hoạt động được đề xuất**, không phải một bộ câu hỏi sao chép không liên quan.

### 9.1. Câu hỏi về mục đích và dữ liệu

1. Dữ liệu nào nhận trực tiếp, thu tự động hoặc suy luận từ dữ liệu đầu vào?
2. Mục đích nào vendor thực hiện thay mặt tổ chức, và có hoạt động độc lập nào không?
3. Có dùng dữ liệu để cải thiện sản phẩm, quảng cáo, huấn luyện model hay bán/chia sẻ tiếp không?
4. Có thể tắt mọi tính năng thu tự động ngoài yêu cầu không?
5. Vendor có dùng dữ liệu tổng hợp, bút danh hoặc dữ liệu thực sự ẩn danh không; bằng chứng đánh giá mức nhận diện là gì?
6. Các field nhạy cảm có thể vô tình đi vào URL, log hoặc ticket hỗ trợ không?

### 9.2. Câu hỏi về kiểm soát

1. Ai có quyền đọc dữ liệu, có tách tenant và quyền nhân viên vendor không?
2. Dữ liệu được bảo vệ khi truyền, lưu, trong backup và khi truy cập hỗ trợ như thế nào?
3. Vendor quản lý secrets, khóa và truy cập quản trị bằng phương pháp nào?
4. Có log truy cập dữ liệu, phát hiện hành vi bất thường và kênh báo sự cố không?
5. Có thể giới hạn dữ liệu theo field/purpose và bảo vệ API bằng identity/authorization không?
6. Có quy trình patching, kiểm thử thay đổi, xử lý lỗ hổng và giám sát cấu hình không?

### 9.3. Câu hỏi về vòng đời và quyền

1. Có hỗ trợ tìm dữ liệu của một chủ thể theo ID có thẩm quyền không?
2. Có cơ chế hỗ trợ truy cập, sửa, hạn chế, xóa/trả hoặc quyền khác khi luật áp dụng không?
3. Khi xóa, dữ liệu ở cache, log, warehouse, index, subprocessor và backup được xử lý thế nào?
4. Có thể phân biệt request đã nhận, đã thực hiện và đã kiểm chứng không?
5. Thời hạn lưu dữ liệu và quy trình kết thúc hợp đồng là gì?
6. Khi processor chuyển giao công việc cho subprocessor, điều kiện và trách nhiệm được duy trì ra sao?

### 9.4. Câu hỏi về quản trị

1. Vendor có danh sách subprocessor và thông báo thay đổi đúng thỏa thuận không?
2. Dữ liệu sẽ được xử lý, lưu hoặc truy cập từ những khu vực pháp lý nào?
3. Có quyền audit, báo cáo độc lập hoặc bằng chứng phù hợp quy mô/rủi ro không?
4. Khi xảy ra sự cố, ai phát hiện, ai thông báo, bằng kênh nào, với mốc thời gian nào?
5. Vendor có thể đổi chính sách bảo mật, model hoặc quyền sử dụng dữ liệu mà không cần quy trình đánh giá không?
6. Có kế hoạch offboarding và thử nghiệm xuất/khôi phục dữ liệu trong tình huống ngừng dịch vụ không?

### Đầu ra thẩm định cần rõ

**Không nên:** “Bảo mật: tốt; vendor được phê duyệt”.

**Nên:** “Vendor nhận email và mã thông báo giao dịch cho P-NOTIFY; role processor theo đánh giá được lưu; không đồng bộ profile đầy đủ; các subprocessor và nơi xử lý đã xem xét; DPA có điều kiện hỗ trợ DSAR; còn một gap về kết quả xóa index cần xử lý trước khi dùng dữ liệu thật; owner và ngày kiểm tra lại được ghi”.

## 10. Đọc chứng nhận, báo cáo và câu trả lời vendor đúng cách

Các bằng chứng như báo cáo kiểm toán độc lập, chứng nhận, kết quả thử xâm nhập, hồ sơ chính sách và kiến trúc có thể giảm công sức thẩm định. Nhưng **bằng chứng cần khớp thực tế dịch vụ và phạm vi hoạt động**.

| Loại bằng chứng | Có ích để xem | Không tự chứng minh |
| --- | --- | --- |
| Chứng nhận quản trị bảo mật | Có hệ thống quản lý và phạm vi được đánh giá | Mọi tính năng cụ thể đều xử lý đúng mục đích |
| Báo cáo kiểm toán kiểm soát | Phạm vi kiểm soát, thời gian, ngoại lệ, trách nhiệm khách hàng | Các thao tác của tổ chức đã được cấu hình đúng |
| Pen-test summary | Rủi ro kỹ thuật tại thời điểm và phạm vi test | Không có lỗ hổng hoặc vendor đáp ứng mọi quyền chủ thể |
| Privacy notice/DPA template | Cam kết, vai trò và các điều khoản được công bố | Hành vi API/SDK thực tế hoàn toàn trùng tài liệu |
| Architecture diagram | Dòng dữ liệu, phân vùng và bên nhận | Không có đường dữ liệu phụ chưa ghi trên sơ đồ |
| Test deletion proof | Khả năng xử lý/xác minh trong một phạm vi | Mọi bản sao và mọi trường hợp đều được xóa |
| Incident history | Quy trình và năng lực phản ứng, các vấn đề đã xảy ra | Tương lai không có sự cố |

### Kiểm tra phạm vi và thời điểm

Báo cáo chỉ áp dụng cho một dịch vụ có thể không bao gồm SDK thử nghiệm hoặc AI add-on. Một chứng nhận hết hạn hoặc vendor vừa đổi subprocessor cần đánh giá lại. Một câu khẳng định “không lưu dữ liệu” phải được đối chiếu với log, backup, retention và đường dữ liệu thực tế; **không tin tuyệt đối một dòng trong tài liệu bán hàng**.

## 11. Đưa ra quyết định: approve, conditional, reject hoặc review

Kết quả thẩm định cần là quyết định **có phạm vi và bằng chứng**, không phải nhãn vĩnh viễn “đối tác an toàn”.

| Trạng thái đề xuất | Ý nghĩa | Hành động |
| --- | --- | --- |
| APPROVED_FOR_SCOPE | Đã đạt tiêu chí cho purpose/dataset/recipient cụ thể | Tích hợp trong phạm vi đã duyệt, giám sát theo kế hoạch |
| CONDITIONALLY_APPROVED | Có điều kiện rõ phải hoàn thành trước từng mức xử lý | Không bật phần rủi ro khi điều kiện chưa đạt; owner và deadline |
| PENDING_INFORMATION | Chưa đủ bằng chứng về vai trò, dữ liệu, subprocessor hoặc kiểm soát | Dùng dữ liệu giả để đánh giá nếu phù hợp; chưa chia sẻ dữ liệu thật ngoài phạm vi |
| REJECTED | Rủi ro không thể chấp nhận hoặc thiếu điều kiện bắt buộc | Không triển khai, tìm phương án khác |
| SUSPENDED | Đang có sự cố, thay đổi lớn hoặc rủi ro chưa được giải quyết | Hạn chế luồng dữ liệu theo kế hoạch đã duyệt, review |
| OFFBOARDING | Đang chấm dứt quan hệ và xử lý dữ liệu | Chuyển/trả/xóa, thu hồi quyền, xác minh kết quả |

### Quản trị ngoại lệ

Một ngoại lệ phải có: **yêu cầu nào chưa đạt, lý do nghiệp vụ, rủi ro đối với cá nhân, phạm vi dữ liệu bị ảnh hưởng, biện pháp bù trừ, người chấp nhận theo thẩm quyền, thời hạn hết hiệu lực, giám sát và kế hoạch khắc phục**.

Ngoại lệ không được dùng để bỏ qua điều kiện bắt buộc theo luật. Nếu rủi ro vượt quyền phê duyệt của nhóm triển khai, phải escalation và không đưa dữ liệu thật vào xử lý trước khi đủ điều kiện.

## 12. Hợp đồng và DPA: biến trách nhiệm thành cam kết thực hiện được

**Data Processing Agreement (DPA)** hoặc các điều khoản xử lý dữ liệu có vai trò quan trọng khi có quan hệ bên kiểm soát–bên xử lý theo pháp luật áp dụng. Nội dung hợp đồng phải phản ánh **ai làm gì với dữ liệu nào** và điều gì xảy ra khi người dùng thực hiện quyền, vendor thay đổi hoặc dịch vụ kết thúc.

### 12.1. Những nhóm điều khoản cần kiểm tra

| Nhóm điều khoản | Những điểm cần thể hiện/đánh giá |
| --- | --- |
| Đối tượng và thời hạn | Dịch vụ, hoạt động xử lý, thời gian, trách nhiệm |
| Mục đích, loại dữ liệu, chủ thể | Không mô tả chung chung “mọi dữ liệu theo yêu cầu” |
| Vai trò pháp lý | Quan hệ controller–processor, vai trò độc lập hoặc chung nếu có |
| Chỉ dẫn | Ai được ra chỉ dẫn, hình thức, phạm vi, cách xử lý chỉ dẫn mâu thuẫn |
| Bảo mật và phân quyền | Nghĩa vụ bảo mật nhân sự, bảo vệ kỹ thuật/tổ chức, truy cập |
| Subprocessor | Điều kiện cho phép, thông báo, trách nhiệm và ràng buộc tương ứng |
| Quyền chủ thể | Cách hỗ trợ xác minh, truy cập, sửa, hạn chế, xóa, cung cấp dữ liệu |
| Sự cố | Phát hiện, thông báo, hợp tác điều tra, đầu mối và bằng chứng |
| Hỗ trợ đánh giá | Thông tin cho đánh giá tác động, audit, kiểm tra và trách nhiệm giải trình |
| Chia sẻ/chuyển dữ liệu | Phạm vi, khu vực, điều kiện, bên nhận, thay đổi |
| Retention | Thời gian và điều kiện giữ dữ liệu, bản sao, log, backup |
| Kết thúc dịch vụ | Trả hoặc xóa dữ liệu, xác nhận kết quả, xử lý bản sao và yêu cầu còn mở |
| Tranh chấp/thay đổi | Escalation, thay đổi điều khoản, nghĩa vụ chuyển giao |

Trong EU GDPR, **Điều 28** là mốc tham chiếu quan trọng đối với quan hệ controller–processor, gồm chỉ dẫn, hỗ trợ quyền chủ thể, subprocessor và kết thúc xử lý trong những điều kiện áp dụng. Không bê nguyên điều khoản GDPR sang mọi quốc gia hoặc mọi quan hệ vendor; Legal/Privacy phải đánh giá khung pháp lý và vai trò thực tế.

### 12.2. Phân biệt DPA với NDA

**NDA** chủ yếu quy định giữ bí mật thông tin. **DPA** đề cập hoạt động xử lý dữ liệu cá nhân, quyền, trách nhiệm, hướng dẫn, bảo mật, bên xử lý phụ, bằng chứng và điều kiện cụ thể. Ký NDA không tự đủ thay cho DPA khi quan hệ phải có cam kết xử lý tương ứng.

### 12.3. Cam kết có thể kiểm thử

Một câu “vendor sẽ hỗ trợ yêu cầu xóa nhanh nhất có thể” khó quản trị. Nên có cơ chế thực hiện: đầu mối, xác thực instruction, cách định vị subject, trạng thái phản hồi, SLA vận hành phù hợp deadline pháp luật, phương án xử lý lỗi, cách xác minh bản sao và escalation.

Tương tự, cam kết “dùng dữ liệu chỉ theo mục đích của khách hàng” phải có mô tả **mục đích thực**, giới hạn secondary use, dữ liệu đầu vào/đầu ra, SDK, log, AI, và thay đổi dịch vụ.

### 12.4. Tránh điều khoản quá rộng

Nếu vendor yêu cầu quyền dùng “mọi dữ liệu được cung cấp để phát triển và cải thiện bất kỳ sản phẩm nào”, tổ chức phải xem đây có phải **mục đích độc lập mới** không, vai trò và căn cứ nào áp dụng, quyền chủ thể ra sao và có thể thương lượng giới hạn/tắt tính năng không. Không mặc định đây là thao tác kỹ thuật vô hại chỉ vì nằm trong điều khoản tiêu chuẩn.

## 13. Quản trị bên xử lý phụ và chuỗi nhà cung cấp

Một processor có thể thuê subprocessor để lưu trữ, giao email, chuyển đổi video, phân tích lỗi hoặc hỗ trợ dịch vụ AI. Chuỗi này làm tăng **khoảng cách giữa quyết định của tổ chức và nơi dữ liệu thật sự được xử lý**.

~~~mermaid
flowchart LR
    C["Tổ chức / bên kiểm soát"] --> A["Processor A:<br/>Email SaaS"]
    A --> B["Subprocessor B:<br/>Cloud storage"]
    A --> D["Subprocessor C:<br/>Delivery telemetry"]
    B -.-> E["Backup/DR"]
    D -.-> F["Hệ thống hỗ trợ"]
    A --> R["Báo cáo phạm vi,<br/>sự cố, DSAR, xóa"]
    R --> C
~~~

### 13.1. Các trường cần biết

| Trường | Lý do |
| --- | --- |
| Subprocessor legal entity | Đúng pháp nhân và đầu mối |
| Hoạt động được giao | Biết dữ liệu dùng cho phần dịch vụ nào |
| Data categories | Chia sẻ trường nào và mức nhạy cảm nào |
| Vị trí xử lý/truy cập | Đánh giá yêu cầu địa phương và chuyển dữ liệu |
| Phạm vi lưu và retention | Tránh bản sao tồn tại không kiểm soát |
| Nghĩa vụ hợp đồng | Quyền, bảo mật, xóa, kiểm tra, sự cố |
| Điều kiện thay đổi | Thông báo/chấp thuận/phản đối nếu áp dụng |
| Hỗ trợ quyền và offboarding | Khi xóa tại A, dữ liệu ở B/C được xử lý thế nào |

### 13.2. Khi vendor thêm subprocessor

Không chỉ cập nhật ô tên công ty. Quy trình gồm:

1. Nhận thông báo/đề xuất thay đổi từ vendor theo điều kiện áp dụng.
2. Định vị dữ liệu và hoạt động nào sẽ chuyển sang bên mới.
3. Đánh giá vai trò, điều kiện, bảo mật, quốc gia truy cập, quyền chủ thể và rủi ro.
4. Xem xét chấp thuận, phản đối hoặc điều chỉnh hợp đồng theo luật và thỏa thuận.
5. Thử các luồng quan trọng và cập nhật data map/vendor register.
6. Theo dõi ngày có hiệu lực, kết quả và các yêu cầu quyền đang chờ.

### 13.3. Trách nhiệm không dừng ở vendor cấp một

Khi một cá nhân yêu cầu xóa, **“chúng tôi đã gọi API của vendor A”** chưa đủ chứng minh dữ liệu tại subprocessor B và C đã xử lý. Tùy quan hệ và luật, processor cần hỗ trợ và chuyển nghĩa vụ tương ứng; tổ chức phải quản trị kết quả và biết điểm nào chưa thể xác minh.

Không gửi instruction trực tiếp cho một đơn vị lạ nếu tổ chức **không có thẩm quyền hoặc kênh hợp lệ**; dùng chuỗi trách nhiệm đã được thỏa thuận và escalation phù hợp.

## 14. Đánh giá chuyển dữ liệu và truy cập xuyên biên giới

Chuyển dữ liệu không chỉ xảy ra khi copy database sang trung tâm dữ liệu nước ngoài. Có thể phát sinh khi nhân viên hỗ trợ vendor từ khu vực khác truy cập từ xa, một subprocessor xử lý log ở quốc gia khác, công cụ AI nhận nội dung qua API hoặc dữ liệu dự phòng được sao lưu nhiều vùng.

### 14.1. Những luồng cần rà soát

- **Nơi lưu vật lý** của database, object storage, backup và log.
- **Nơi vận hành truy cập** của nhân sự vendor hoặc dịch vụ hỗ trợ từ xa.
- **Luồng API/SDK** gửi dữ liệu tới endpoint, analytics và công cụ AI.
- **Bên xử lý phụ** được thuê ở quốc gia khác.
- **Chuyển ngược dữ liệu/return** khi hỗ trợ, xuất báo cáo, điều tra sự cố.
- **Thay đổi vùng** tự động khi hệ thống failover hoặc khôi phục thảm họa.

### 14.2. Hồ sơ đánh giá cần có

| Nhóm | Bằng chứng |
| --- | --- |
| Luồng | Source, destination, actor, data category, recipient |
| Mục đích | Vì sao cần chuyển; có giải pháp ít dữ liệu hơn không? |
| Vai trò | Ai quyết định mục đích, ai xử lý theo chỉ dẫn? |
| Điều kiện | Đánh giá pháp lý theo chế độ áp dụng và các cơ chế cần thiết |
| Bảo vệ | Mã hóa, IAM, giới hạn quyền, monitoring và khả năng giải trình |
| Bên nhận tiếp | Subprocessor, nơi hỗ trợ, cơ chế thay đổi |
| Quyền và vòng đời | Cách hỗ trợ DSAR, lưu, xóa, trả, sao lưu |
| Phê duyệt | Người chịu trách nhiệm, thời điểm, điều kiện và review lại |

**Pháp luật khác nhau có cơ chế khác nhau.** Với GDPR, Chương V là tài liệu quan trọng khi đánh giá việc chuyển dữ liệu cá nhân ra ngoài phạm vi tương ứng; ở Việt Nam cần xem yêu cầu của pháp luật bảo vệ dữ liệu cá nhân và quy định liên quan có hiệu lực. Không tuyên bố “đã hợp pháp” chỉ vì dùng TLS hoặc chọn một vùng cloud.

### 14.3. Thay đổi failover cần kiểm soát

Nếu vendor tự chuyển xử lý từ vùng được duyệt sang vùng chưa được đánh giá khi xảy ra sự cố, **một quyết định hạ tầng có thể trở thành thay đổi luồng dữ liệu**. Chính sách cần yêu cầu vendor công bố những trường hợp này và tổ chức có thể lựa chọn cấu hình, giám sát hoặc kế hoạch xử lý phù hợp.

## 15. Kiểm soát mục đích, điều kiện và lựa chọn sau khi chia sẻ

Quản trị vendor không chỉ bảo đảm dữ liệu được gửi an toàn; còn phải bảo đảm **dữ liệu không được gửi hoặc sử dụng cho mục đích chưa đủ điều kiện**.

### 15.1. Tách các loại mục đích

| Hoạt động | Ví dụ | Điểm quản trị |
| --- | --- | --- |
| Cung cấp chức năng | Gửi mã xác thực, thông báo bài học | Chỉ dữ liệu cần cho chức năng, cơ sở/điều kiện riêng |
| Tiếp thị | Gửi ưu đãi, xây nhóm quảng cáo | Rà soát điều kiện, lựa chọn, ngừng gửi và downstream |
| Phân tích sản phẩm | Đo mức sử dụng có thể liên kết người dùng | Field/event, khả năng nhận diện và mục đích |
| Phát triển AI | Dùng nội dung/tiến độ huấn luyện mô hình | Mục đích mới, quyền dùng dữ liệu, output, bản sao và vendor |
| Bảo mật | Log phục vụ phát hiện lạm dụng | Tối thiểu hóa, quyền truy cập và retention phù hợp |

Không dùng một nhãn **“cải thiện dịch vụ”** để gộp mọi hoạt động quảng cáo, profiling, huấn luyện AI, hỗ trợ và bảo mật. Mục đích và căn cứ/điều kiện phải đủ cụ thể để quyết định trường, bên nhận, thời gian lưu và quyền.

### 15.2. Trước khi bật SDK

Một công cụ analytics có thể tự gửi URL, IP, cookie, ID thiết bị và sự kiện khi script khởi tạo. Quy trình review phải kiểm tra **payload thực tế và thời điểm gửi**, không chỉ đọc tài liệu. Với hoạt động dựa trên consent, nếu chưa xác minh đủ điều kiện, SDK hoặc phần chức năng liên quan không được tự khởi chạy theo nhánh fail-open.

### 15.3. Khi người dùng đổi lựa chọn

Nếu quyền lựa chọn hoặc điều kiện xử lý thay đổi, cần xem tác động tới:

1. Frontend SDK và app phiên đang mở.
2. API và service tạo dữ liệu.
3. Queue và job đã lên lịch.
4. Kho phân tích, feature store và dữ liệu dẫn xuất.
5. Vendor và subprocessor đang nhận dữ liệu.
6. Retention và quyền xóa/hạn chế đối với dữ liệu đã xử lý.

Một cờ WITHDRAWN trong giao diện không chứng minh nhà cung cấp đã dừng. Cần **phiên bản trạng thái, kiểm tra lại trước side effect và bằng chứng lan truyền** theo phạm vi đã duyệt.

## 16. Các kiểm soát kỹ thuật phải đối chiếu với hợp đồng

Policy và DPA phải có khả năng thực thi bằng kiến trúc. Security/Engineering cần kiểm tra **kênh, dữ liệu, quyền, quan sát và cách dừng luồng**.

| Kiểm soát | Ví dụ thực thi | Kiểm thử cần có |
| --- | --- | --- |
| Recipient allowlist | Chỉ gửi tới tenant/vendor endpoint đã duyệt | Request tới đích khác bị chặn |
| Field allowlist | Gửi email + mã thông báo thay vì full profile | Trường dư không được gửi/lưu |
| Tenant/subject binding | API chỉ thao tác tài khoản của controller đúng | Test wrong-tenant/wrong-subject |
| Workload identity | Credential riêng cho service, phạm vi nhỏ | Credential sai không đọc được dữ liệu |
| Encryption | Bảo vệ truyền và lưu theo rủi ro | Kiểm tra cấu hình và quyền khóa |
| Egress monitoring | Quan sát dữ liệu/đích ra ngoài trong khả năng hợp lệ | Phát hiện endpoint hoặc luồng mới |
| Choice/purpose gate | Chỉ chạy tracking đúng điều kiện | Test trạng thái UNKNOWN/DENIED/WITHDRAWN |
| Controlled logging | Metadata audit tối thiểu, không raw PII | Fault injection với canary giả lập |
| Request version/idempotency | Tránh lệnh xóa/gửi bị lặp hoặc đảo thứ tự | Retry, duplicate, stale event |
| Scoped deletion | Chỉ xóa phần được duyệt và theo dõi các bản sao | So kết quả từng dataset/vendor |
| Restore safeguards | Ngăn tái sinh dữ liệu đã xóa hợp lệ sau restore | Diễn tập khôi phục với dữ liệu thử |

### Một lỗi có tác động lớn

Một endpoint gửi toàn bộ thông tin học viên cho nhà cung cấp AI dù tính năng chỉ yêu cầu trích xuất chủ đề. Mã hóa đường truyền không khắc phục được việc **gửi quá nhiều dữ liệu**. Cần giảm payload, tách dữ liệu không cần, giới hạn lưu/huấn luyện và đánh giá lại purpose/recipient.

### Quyền truy cập của nhân viên vendor

Nếu hỗ trợ kỹ thuật cần đọc production, nên có cơ chế cấp quyền đúng phạm vi, có thời hạn, xác minh danh tính, log và review. Không cấp tài khoản admin chia sẻ chỉ vì vendor có tên trong hợp đồng và đã hoàn thành một lần due diligence.

## 17. Hỗ trợ quyền của chủ thể qua nhà cung cấp

Khi cá nhân yêu cầu truy cập, sửa, hạn chế, xóa hoặc quyền khác, tổ chức cần biết **dữ liệu ở vendor nào, ai có quyền ra chỉ dẫn và khi nào công việc thật sự hoàn tất**.

### 17.1. Workflow phối hợp

~~~mermaid
sequenceDiagram
    participant U as Chủ thể
    participant O as Privacy Operations
    participant L as Legal/Privacy
    participant D as Data / Engineering
    participant V as Vendor processor
    participant S as Subprocessor
    U->>O: Gửi yêu cầu quyền
    O->>L: Xác minh loại quyền / điều kiện / phạm vi
    L->>D: Phần cần thực hiện
    D->>V: Instruction bảo mật + scope
    V->>S: Chuyển instruction nếu thuộc phạm vi
    S-->>V: Kết quả và ngoại lệ
    V-->>D: ACK / EXECUTED / VERIFIED
    D-->>O: Bằng chứng từng hệ thống và phần mở
    O-->>U: Phản hồi đúng tình trạng
~~~

### 17.2. Phân biệt bốn kết quả

| Kết quả | Có thể khẳng định | Không được khẳng định |
| --- | --- | --- |
| SENT | Yêu cầu đã được phát đi theo kênh được phê duyệt | Vendor đã nhận |
| ACKNOWLEDGED | Vendor xác nhận tiếp nhận | Dữ liệu đã sửa/xóa |
| EXECUTED | Vendor báo đã chạy tác vụ | Mọi bản sao và hệ thống downstream đã kiểm chứng |
| VERIFIED | Phạm vi đã được đối chiếu theo tiêu chí phù hợp | Không tồn tại mọi bản sao không thể quan sát |

### 17.3. Điều khoản và năng lực vendor cần có

- Kênh tiếp nhận instruction có xác thực và kiểm soát tenant.
- Cách định vị chủ thể bằng ID/phương thức phù hợp, tránh gửi giấy tờ nhạy cảm không cần thiết.
- SLA nội bộ tương thích với thời hạn pháp lý của quy trình, không tùy tiện thay thế quy định.
- Tách trạng thái theo dataset/bản sao/subprocessor.
- Có cách xử lý khi vendor không tìm thấy dữ liệu, timeout, sai identity mapping hoặc có ngoại lệ.
- Có đường trả dữ liệu an toàn khi quyền truy cập/cung cấp được chấp thuận.
- Không tự cung cấp dữ liệu người khác hoặc toàn bộ tenant chỉ vì có một yêu cầu.

**Không buộc vendor xử lý vượt quyền.** Với những hoạt động bên nhận có vai trò kiểm soát độc lập, cần đánh giá trách nhiệm và cách chuyển/tiếp nhận quyền riêng, thay vì giả định có thể ra một lệnh kỹ thuật xóa toàn bộ.

## 18. Sự cố, vi phạm và nghĩa vụ phối hợp

Một sự cố tại vendor có thể liên quan tới quyền truy cập trái phép, sai cấu hình, chia sẻ sai mục đích, xóa nhầm, mất backup hoặc sử dụng dữ liệu ngoài phạm vi. **Không cần có hacker mới có khả năng phát sinh tác động quyền riêng tư**.

### 18.1. Khi vendor báo sự cố

1. Xác định kênh thông báo có xác thực và người chịu trách nhiệm nhận.
2. Ghi thời điểm, dịch vụ, hoạt động, loại dữ liệu và phạm vi được biết.
3. Yêu cầu vendor hạn chế tác động, bảo vệ bằng chứng và nêu những gì đã/ chưa xác minh.
4. Kiểm tra kết nối, credential, egress, access và những bên xử lý phụ có liên quan.
5. Kích hoạt điều tra Security, Privacy/Legal và owner theo mức rủi ro.
6. Đánh giá nghĩa vụ thông báo/báo cáo theo luật áp dụng do người có thẩm quyền quyết định.
7. Theo dõi khắc phục, kiểm tra lại và cập nhật vendor risk register.

### 18.2. Bộ thông tin tối thiểu cần yêu cầu

| Dữ kiện | Cách thể hiện hữu ích |
| --- | --- |
| Timeline | Mốc bắt đầu, phát hiện, containment và xác minh, nêu độ chắc chắn |
| Data scope | Loại trường và nhóm chủ thể, không gửi full record nếu không cần |
| Access/processing | Đã đọc, xuất, sửa, mất, gửi sai, hay mới có khả năng? |
| Root cause | Cấu hình, mã, quyền, nhân sự, subprocessor, thay đổi |
| Containment | Khóa, endpoint, quyền, job, token đã được xử lý |
| Bản sao | Cache, log, backup, export và subprocessor có liên quan |
| Open questions | Dữ liệu nào chưa xác minh, bằng chứng nào còn thiếu |
| Remediation | Owner, ngày mục tiêu, kiểm chứng và phương án phòng tái diễn |

### 18.3. Hai lỗi quản trị thường gặp

**“Vendor nói không có vấn đề”:** Không đủ nếu không có phạm vi kiểm tra, nguồn bằng chứng và giới hạn quan sát.

**“Tổ chức đã dừng API nên hết sự cố”:** Dữ liệu có thể đã được nhận, sao chép hoặc dùng trước khi ngắt kết nối. Cần điều tra **tác động đã xảy ra** và các trách nhiệm còn lại.

## 19. Retention, xóa và trả dữ liệu khi hợp tác còn hiệu lực

Chính sách lưu giữ không chỉ nằm trong database nội bộ. Vendor có thể giữ dữ liệu tại kho chính, log, cache, bảng dẫn xuất, snapshot, backup và hệ thống của subprocessor.

### 19.1. Ma trận vòng đời tại vendor

| Nơi tồn tại | Câu hỏi | Biện pháp quản trị |
| --- | --- | --- |
| Kho phục vụ dịch vụ | Dữ liệu giữ bao lâu và theo sự kiện nào? | Retention và trách nhiệm đã được duyệt |
| Cache/index | Sau sửa/xóa còn hiển thị không? | TTL/invalidation và kiểm tra |
| Log | Có email, ID thiết bị hoặc nội dung không? | Logging tối thiểu, phân quyền và thời hạn |
| Export hỗ trợ | Nhân viên vendor có tải file không? | Kiểm soát tạo/xem/xóa file và bằng chứng |
| Analytics/feature | Có dữ liệu cá nhân dẫn xuất không? | Lineage, scope và đánh giá xử lý |
| Backup/snapshot | Khả năng xóa chọn lọc và restore ra sao? | Vòng quay, bảo vệ, restore guard |
| Subprocessor | Dữ liệu đi tiếp và được giữ thế nào? | Chuỗi trách nhiệm và xác nhận |

### 19.2. Phân biệt xóa, ẩn danh và hạn chế

Bút danh hoặc hash có thể vẫn liên kết tới cá nhân; không coi là ẩn danh chỉ vì loại bỏ tên. Nếu vendor giữ một phần hồ sơ do nghĩa vụ hợp lệ, cần xác định **loại bản ghi, mục đích, thời hạn, quyền truy cập và cách ngừng dùng cho các mục đích khác**. Không dùng “backup” hoặc “compliance” như lý do chung để giữ mọi dữ liệu vô hạn.

### 19.3. Chống phục hồi sai phạm vi

Khi backup của vendor được restore, dữ liệu trước lệnh xóa hoặc withdrawal có thể tái xuất hiện. Cần hỏi vendor về **cơ chế không đưa dữ liệu đã xử lý xóa/hạn chế hợp lệ vào hoạt động mới**. Deletion ledger tối thiểu hoặc phương án tương đương cần được thiết kế theo quy định và phải có test.

### 19.4. Chứng cứ khi vendor thực hiện xóa

Một certificate hoặc email xác nhận có ích nhưng chưa chắc đủ với tác động cao. Có thể cần kết quả theo dataset, hệ thống, subprocessor, phạm vi backup, ngoại lệ và kế hoạch xử lý còn mở. Không đòi nhà cung cấp gửi lại toàn bộ PII đã xóa làm bằng chứng nếu có cách kiểm chứng ít dữ liệu hơn.

## 20. Giám sát trong vận hành và phát hiện thay đổi

Sau khi vendor được duyệt, tổ chức phải phát hiện sự khác biệt giữa **điều đã phê duyệt** và **dữ liệu đang được xử lý thực tế**.

### Những tín hiệu cần theo dõi

| Tín hiệu | Ví dụ | Hành động |
| --- | --- | --- |
| API/SDK gửi trường mới | SDK bổ sung ID thiết bị hoặc URL chi tiết | Chặn/đánh giá field và mục đích |
| Recipient mới | Telemetry gửi tới endpoint phụ | Xác minh vendor/subprocessor và hợp đồng |
| Thay đổi địa điểm | Tính năng failover sang vùng mới | Xem chuyển dữ liệu và rủi ro |
| Thay đổi policy/DPA | Vendor sửa quyền dùng dữ liệu để huấn luyện | Review và quyết định trước khi tiếp tục mục đích mới |
| Sự cố bảo mật | Truy cập trái phép hoặc lỗi export | Incident workflow, evidence, remediation |
| DSAR thất bại | Vendor không phản hồi/xóa sai phạm vi | Escalation, test và cập nhật hợp đồng |
| SLA trễ | ACK/execution hoặc khắc phục quá hạn | Owner và kế hoạch xử lý |
| Chứng nhận hết hiệu lực | Tài liệu không còn bao phủ dịch vụ hiện tại | Yêu cầu bằng chứng cập nhật |
| Thay đổi subprocessor | Vendor thuê đơn vị AI/lưu trữ khác | Reassessment theo phạm vi |
| Nhu cầu mới | Product thêm dùng dữ liệu cho ads | Approval theo activity mới |

### Event-driven review khác periodic review

**Đánh giá định kỳ** kiểm tra vendor đang được vận hành đúng như đã duyệt và hồ sơ có còn hiệu lực không. **Đánh giá theo sự kiện** kích hoạt khi rủi ro hoặc hoạt động thay đổi; không đợi đến ngày audit hằng năm nếu SDK đã gửi dữ liệu sang đích mới ngay hôm nay.

### Chỉ số không nên đánh lừa

Tỷ lệ “100% vendor đã có hợp đồng” không cho biết dữ liệu thực tế có vượt mục đích, subprocessor đã được xem hay việc xóa có khả thi. Cần nhìn thêm **coverage theo luồng dữ liệu, số điểm mù, trạng thái quyền, vi phạm SLA, thay đổi chưa phê duyệt và bằng chứng thực tế**.

## 21. Kiểm toán và truy vết quyết định

Một quy trình quản trị nhà cung cấp phải trả lời được câu hỏi của người kiểm tra:

> “Vì sao tổ chức dùng vendor này với dữ liệu của nhóm người đó, ai đã phê duyệt, đã kiểm tra những gì và chứng cứ nào cho thấy việc xử lý còn nằm trong phạm vi được phép?”

### Hồ sơ nên liên kết

1. **Business justification:** lý do sử dụng và lựa chọn thay thế.
2. **Data scope:** nhóm chủ thể, dataset, purpose, loại dữ liệu và recipient.
3. **Role/legal review:** quyết định vai trò, điều kiện và trường hợp cần đánh giá pháp lý.
4. **Risk assessment:** tiêu chí, mức rủi ro, vấn đề, owner và biện pháp.
5. **DPA/contract:** phiên bản, điều khoản liên quan và trách nhiệm.
6. **Architecture/test:** data flow, kiểm tra API/SDK, quyền và các điểm xử lý thực tế.
7. **Operational records:** sự cố, yêu cầu quyền, SLA và kết quả xác minh.
8. **Change history:** sửa mục đích, field, vendor, subprocessor hoặc địa điểm.
9. **Offboarding evidence:** trả/xóa dữ liệu, thu hồi quyền, các vấn đề còn mở.

### Bằng chứng có thời hạn và quyền truy cập

Vendor register và audit trail có thể chứa tên nhân viên, contact của người phụ trách, tham chiếu chủ thể hoặc chi tiết rủi ro. Phải quản trị chúng như dữ liệu cần bảo vệ: **chỉ thu điều cần thiết, phân quyền, có thời hạn, không để thành kho hồ sơ người dùng thứ hai**.

### Audit không thay công việc vận hành

Một bản báo cáo đẹp nhưng thiếu kiểm tra data egress, quyền và xóa khi sự cố xảy ra không chứng minh hệ thống đang tuân thủ. Bằng chứng cần xuất phát từ **thực tế hoạt động được quan sát** trong phạm vi có thể kiểm tra.

## 22. Phân định trách nhiệm bằng RACI

RACI sử dụng **R = người thực hiện, A = người chịu trách nhiệm cuối cho nhiệm vụ, C = người cần tham vấn, I = người được thông tin**. Bảng sau mang tính gợi ý, cần hiệu chỉnh theo ủy quyền thật và pháp luật áp dụng.

| Công việc | Business Owner | Privacy/Legal | Procurement/Vendor | Security | Data/Engineering | SRE/Operations |
| --- | --- | --- | --- | --- | --- | --- |
| Nhu cầu kinh doanh và lựa chọn thay thế | A/R | C | C | C | C | I |
| Đánh giá vai trò, căn cứ, quyền, chuyển dữ liệu | C | A/R | C | C | C | I |
| Đánh giá kỹ thuật và bảo mật | C | C | C | A/R | R theo hệ thống | C |
| Thẩm định hợp đồng/DPA | C | A về nội dung quyền riêng tư | R điều phối ký kết | C | C | I |
| Quản lý vendor register và kỳ review | A về vendor mình sở hữu | C | R | C | C | I |
| Triển khai field/recipient/tenant controls | A về yêu cầu nghiệp vụ | C | I | C/Reviewer | R | R phần hạ tầng |
| Điều phối xử lý quyền ở vendor | I | A về phạm vi/quyết định | R liên lạc vendor | C | R thao tác kỹ thuật | C |
| Triage sự cố kỹ thuật | I | C | R liên hệ vendor | A/R | R hỗ trợ | R hỗ trợ |
| Xác định nghĩa vụ thông báo sự cố | C | A/R | C | C đưa bằng chứng | I | I |
| Quyết định giảm hoặc dừng dùng vendor | A theo thẩm quyền kinh doanh/rủi ro | C theo nghĩa vụ pháp lý | R điều phối | C | C | C |
| Trả, xóa dữ liệu khi offboarding | A về kết thúc quan hệ | C/A về yêu cầu pháp lý được xác định | R quản lý đối tác | C | R phần dữ liệu | R phần hạ tầng |

**Lưu ý về accountable:** Một số hàng có trách nhiệm theo những chiều khác nhau (nghiệp vụ, pháp lý và triển khai). Khi ban hành RACI nội bộ, hãy **tách công việc thành quyết định đủ nhỏ** để mỗi quyết định có một A rõ ràng; ví dụ tách “phê duyệt nghĩa vụ xóa” khỏi “thực thi và xác minh việc xóa”.

### Ba lỗi giao trách nhiệm

1. **“Vendor tự chịu trách nhiệm tất cả”:** Không có business owner để kiểm tra việc xử lý thay mặt.
2. **“Security đã đánh giá nên mọi hoạt động đều hợp pháp”:** Nhầm kiểm soát an ninh với điều kiện xử lý và quyền chủ thể.
3. **“Privacy tự đi kiểm tra API”:** Privacy quyết định phạm vi, nhưng kiểm soát kỹ thuật cần owner Engineering/Security và evidence.

## 23. Chỉ số quản trị và kỳ đánh giá

### Bộ chỉ số tham khảo

| KPI/KRI | Mục tiêu | Hạn chế cần lưu ý |
| --- | --- | --- |
| Tỷ lệ vendor xử lý PII có owner/role | Biết ai chịu trách nhiệm | Nhãn role không thay đánh giá hoạt động thật |
| Tỷ lệ activity có purpose và data map | Nắm luồng dùng dữ liệu | Map có thể thiếu SDK/job phụ |
| Số vendor có subprocessor chưa đánh giá | Phát hiện chuỗi không kiểm soát | Cần đối chiếu phạm vi và rủi ro |
| Số hoạt động chưa có legal/privacy approval | Chặn phát sinh dữ liệu ngoài điều kiện | Cần phân biệt activity mới và thay đổi không trọng yếu |
| Tỷ lệ vendor có bằng chứng hợp lệ còn hiệu lực | Giảm khoảng trống due diligence | Chứng nhận không chứng minh mọi control |
| Số vendor có data field drift | Phát hiện truyền dư dữ liệu | Cần test payload thực |
| Tỷ lệ quyền chủ thể tại vendor có kết quả VERIFIED | Đo khả năng thực thi quyền | ACK không phải thực thi |
| Số sự cố/khắc phục quá hạn | Quản lý rủi ro đang mở | Không đánh đổi việc báo cáo trung thực để làm đẹp tỷ lệ |
| Số hợp đồng sắp hết hạn chưa có offboarding plan | Ngăn bỏ quên dữ liệu | Phân biệt gia hạn có điều kiện và kết thúc |
| Tỷ lệ thay đổi vendor được review trước production | Quản trị thay đổi | Review hình thức không đủ nếu thiếu test |

### Cách đặt nhịp

Vendor ít rủi ro có thể được rà soát khi có thay đổi hoặc theo chu kỳ phù hợp; vendor rủi ro cao cần tần suất, chủ sở hữu và phương thức giám sát sâu hơn. **Không tự suy ra số tháng bắt buộc** nếu chưa có chính sách tổ chức và quy định cụ thể.

### Cảnh báo theo ngưỡng

Đặt ngưỡng theo dữ liệu thật, chẳng hạn:

- Có activity truyền PII nhưng thiếu owner hoặc purpose đã được duyệt.
- Một subprocessor mới xuất hiện mà chưa có đánh giá/điều kiện cần thiết.
- Có DSAR gần deadline nhưng processor vẫn chỉ trả ACK.
- Vendor không xử lý high-risk finding trong thời hạn đã duyệt.
- Có dữ liệu đi tới endpoint/vùng mới ngoài data map.
- Có lệnh xóa trước đó nhưng restore làm dữ liệu tái xuất hiện.

Ngưỡng này nên tạo **work item có owner và SLA/escalation**, không chỉ gửi email thông báo không ai theo dõi.

## 24. Offboarding: kết thúc dịch vụ nhưng không bỏ quên dữ liệu

Một quan hệ vendor có thể kết thúc vì chi phí, đổi kiến trúc, vi phạm cam kết, mua bán/sáp nhập hoặc sản phẩm ngừng hoạt động. **Tắt API key không có nghĩa bên nhận đã trả hoặc xóa dữ liệu.**

### 24.1. Quy trình offboarding tám bước

1. **Xác định hoạt động phải chấm dứt:** purpose, dataset, luồng, dịch vụ, người dùng bị ảnh hưởng.
2. **Kiểm tra nghĩa vụ hợp đồng và pháp luật:** điều kiện trả/xóa, ngoại lệ lưu, cơ chế bảo vệ dữ liệu trong quá trình chuyển.
3. **Khóa luồng dữ liệu mới phù hợp:** tắt SDK, API, batch/export, tài khoản dịch vụ; không tạo thêm bản sao ngoài phạm vi.
4. **Chuyển dữ liệu cần thiết và được phép:** định dạng, integrity, quyền truy cập, đối soát; tránh sao chép mọi dữ liệu lịch sử nếu không cần.
5. **Yêu cầu vendor xử lý dữ liệu còn giữ:** kho chính, cache, log, backup, tài liệu hỗ trợ, subprocessor.
6. **Thu hồi quyền:** credential, token, khóa, tài khoản nhân viên, kênh hỗ trợ và webhook.
7. **Xác minh kết quả:** per-system status, ngoại lệ hợp lệ, quyền chủ thể còn mở, thời hạn các bản sao được giữ.
8. **Đóng hồ sơ có bằng chứng:** owner phê duyệt, giữ tài liệu cần thiết, đánh dấu rủi ro tồn đọng và review khi có yêu cầu.

### 24.2. Danh mục kiểm tra

| Thành phần | Câu hỏi trước khi đóng hợp đồng |
| --- | --- |
| Dữ liệu đang hoạt động | Đã ngừng gửi và dùng dữ liệu tại vendor cũ chưa? |
| Dữ liệu cần trả | Tổ chức có nhận đủ bản xuất với integrity, quyền và định dạng phù hợp không? |
| Dữ liệu cần xóa | Có chỉ dẫn rõ và xác nhận phần xử lý thực tế không? |
| Dữ liệu phải giữ hợp lệ | Có căn cứ, mục đích, thời gian và hạn chế truy cập không? |
| Bản sao | Cache, search, log, backup, export và subprocessor xử lý thế nào? |
| Quyền truy cập | Service account, nhân viên vendor, admin, secrets, token đã được thu hồi chưa? |
| Quyền chủ thể đang chờ | Ai tiếp nhận, deadline và bằng chứng được bàn giao ra sao? |
| Sự cố và tranh chấp | Có open incident, legal hold hoặc nghĩa vụ điều tra không? |
| Audit | Ai ký xác nhận, ngày nào và mức độ chắc chắn của kết quả? |

### 24.3. Khi vendor không chứng minh được đã xóa

Không tự điền **DELETED** để hoàn thành KPI. Ghi trạng thái UNVERIFIED/OPEN, phạm vi dữ liệu, điều khoản liên quan, hành động yêu cầu, owner, escalation và biện pháp bảo vệ tạm thời phù hợp. Legal/Privacy đánh giá hệ quả pháp lý; Vendor Management xử lý hợp đồng; Security/Engineering cung cấp evidence và ngăn luồng mới.

### 24.4. Chuyển từ vendor cũ sang vendor mới

Một migration có thể làm **nhân đôi dữ liệu cá nhân** ở hai bên. Kế hoạch phải đặt mốc cutover, dữ liệu tối thiểu được phép chuyển, thời gian coexistence, khả năng rollback, chặn job đồng bộ cũ và điều kiện xóa phần không cần sau migration. Không mặc định restore bản production đầy đủ cho vendor mới chỉ để kiểm tra tích hợp.

## 25. Kiến trúc quản trị: gắn policy với data flow và hành động thực tế

Khi một tổ chức có nhiều vendor, chỉ lưu tài liệu trong thư mục hợp đồng chưa đủ. Cần liên kết những quyết định quản trị với **điểm kiểm soát kỹ thuật**.

~~~mermaid
flowchart LR
    P["Policy + Purpose Register"] --> A["Vendor / Activity Register"]
    I["Data Inventory + Lineage"] --> A
    A --> R["Risk / Approval / Contract"]
    R --> E["Enforcement:<br/>API, SDK, Queue, IAM"]
    E --> V["Vendor + Subprocessor"]
    V --> O["Outcome / Evidence"]
    O --> M["Monitoring + Reassessment"]
    M --> R
    O --> D["DSAR / Retention / Incident"]
    D --> M
~~~

### 25.1. Phân biệt quyết định và thi hành

**Policy decision** nói hoạt động nào được phép trong phạm vi đã được duyệt. **Enforcement** ngăn thao tác ngoài phạm vi tại nơi dữ liệu được đọc, sao chép hoặc xuất. **Evidence** cho thấy quyết định và hành động đã diễn ra ở những điểm nào. Cả ba cần thiết; một checklist duyệt vendor không thay cơ chế chặn data egress.

### 25.2. Ví dụ kiểm soát export theo mục đích

~~~typescript
type VendorExport = {
  vendorId: string;
  activityId: string;
  purposeId: string;
  tenantRef: string;
  datasetId: string;
  requestedFields: string[];
  recipientRef: string;
};

async function mayExport(
  caller: VerifiedWorkloadIdentity,
  request: VendorExport
): Promise<"ALLOW" | "BLOCK" | "REVIEW"> {
  if (!await isAuthorizedForTenant(caller, request.tenantRef)) {
    return "BLOCK";
  }

  const approval = await getActiveApprovedVendorActivity(
    request.vendorId, request.activityId
  );
  if (!approval) return "REVIEW";

  if (!approval.matchesPurposeDatasetAndRecipient(request)) {
    return "BLOCK";
  }

  if (!request.requestedFields.every(
    field => approval.approvedFields.includes(field)
  )) {
    return "BLOCK";
  }

  const conditions = await getCurrentApprovedConditions(request);
  if (conditions !== "SATISFIED") return "BLOCK";

  return "ALLOW";
}

// Tại nơi phát dữ liệu cần kiểm tra authorization/policy version
// và áp dụng dữ liệu thật đúng schema, không chỉ kiểm tra ở UI.
~~~

Đây là **giả mã**, không phải chức năng production. Những thành phần như điều kiện pháp lý, xác minh chủ thể, đồng ý nếu cần, phân quyền credential, chống TOCTOU/race, retry và log phải được thiết kế riêng. Quan trọng nhất là dữ liệu không được xuất chỉ vì một vendor được đánh dấu “approved” cho **một activity khác**.

### 25.3. Hành vi khi thiếu policy

Không cho qua mọi luồng khi registry lỗi. Với hoạt động phụ thu/chia sẻ dữ liệu cá nhân chưa đủ điều kiện, cần **chặn side effect và có cảnh báo**; với chức năng thiết yếu độc lập, thiết kế degraded mode theo yêu cầu đã được đánh giá. Khi DSAR intake lỗi, cần kênh tiếp nhận dự phòng có kiểm soát, không làm mất yêu cầu.

## 26. Case study A — Nền tảng học thuê công cụ phân tích

### Bối cảnh

Một nền tảng học muốn biết bài nào giúp học viên hoàn thành khóa học. Vendor Analytics A đề nghị triển khai SDK thu **user ID, URL chi tiết, thông tin thiết bị, IP và sự kiện click**. Marketing muốn tận dụng dữ liệu để nhắm mục tiêu ưu đãi. Vendor A có subprocessor B lưu log và đề xuất dùng dữ liệu để cải thiện mô hình AI của họ.

### 26.1. Phân tích nhu cầu và dữ liệu

| Đề xuất | Đánh giá |
| --- | --- |
| Đếm lượt hoàn thành theo bài học | Có thể xem phương án tổng hợp, không cần mọi định danh |
| Dùng user ID ổn định | Cần chứng minh mức cần thiết và kiểm soát liên kết |
| Thu IP/URL/thiết bị tự động | Kiểm tra payload SDK và điều kiện; giảm trường nếu không cần |
| Dùng dữ liệu cho quảng cáo | Mục đích riêng, không tự suy ra từ phân tích học tập |
| Vendor dùng cho huấn luyện AI | Có thể là hoạt động/mục đích khác; cần review vai trò, quyền và hợp đồng |
| Subprocessor B lưu log | Cần biết loại dữ liệu, nơi lưu, thời hạn và cơ chế thông báo |

### 26.2. Quy trình quản trị

1. Product viết mục đích đo lường và tập kết quả tối thiểu.
2. Data Owner lập danh sách event/field, nhóm chủ thể và data flow.
3. Privacy/Legal đánh giá điều kiện xử lý và việc tái sử dụng dữ liệu.
4. Security test SDK thực tế trên dữ liệu giả, đặc biệt request trước khi có điều kiện phù hợp.
5. Vendor Management thẩm định A/B, hợp đồng, subprocessor và địa điểm.
6. Rủi ro về training AI và quảng cáo được xử lý bằng điều khoản/cấu hình riêng hoặc không sử dụng phần tính năng đó.
7. Chỉ triển khai luồng đã duyệt; có monitoring thay đổi SDK và payload.
8. Thiết kế retention, quyền chủ thể, xóa tại vendor và phương án offboarding.

### 26.3. Kiểm thử chấp nhận

- SDK **không phát dữ liệu** cho activity cần điều kiện chưa được xác minh.
- Payload không chứa trường nằm ngoài field contract.
- Thay user hoặc tenant không tạo nhầm attribution giữa học viên.
- Sự kiện marketing không được phát chỉ vì analytics đã được duyệt.
- Vendor không nhận training data ngoài phạm vi đã thỏa thuận.
- Khi một học viên thay đổi lựa chọn hoặc yêu cầu quyền hợp lệ, có đường điều phối và bằng chứng.
- Khi SDK được nâng phiên bản, regression test phát hiện trường/endpoint mới.

### 26.4. Quyết định mẫu

**Cho phép có điều kiện** đối với tập event tổng hợp tối thiểu nếu kiểm soát cần thiết và hợp đồng được hoàn thiện; **chưa cho phép** dùng dữ liệu cho quảng cáo hoặc training AI khi chưa có review độc lập. Đây chỉ là minh họa cách phân phạm vi quyết định, không kết luận về tính hợp pháp trong một tình huống thật.

## 27. Case study B — Sàn bán hàng và đơn vị giao vận

### Bối cảnh

Khách An đặt hàng gửi cho Bình. Sàn chuyển số điện thoại và địa chỉ Bình tới đơn vị giao vận C. C dùng một ứng dụng định tuyến của đối tác D và lưu chứng từ vận chuyển theo quy trình riêng. Bình, dù không có tài khoản mua hàng, yêu cầu xóa số điện thoại sau khi giao xong.

### Câu hỏi quản trị

1. C là processor, controller độc lập hay có các vai trò khác nhau theo hoạt động?
2. Những dữ liệu nào sàn thật sự cần gửi để giao hàng?
3. D có được nhận dữ liệu định danh đầy đủ, hay chỉ cần chỉ dẫn tuyến đường ít dữ liệu hơn?
4. Ai thông tin cho Bình và qua kênh nào họ thực hiện quyền?
5. Việc xóa số điện thoại có ngoại lệ lưu hợp lệ với giao dịch/chứng từ nào?
6. Ai có quyền chỉ dẫn C và theo dõi dữ liệu tại D?

### Bảng xử lý

| Nơi lưu/hoạt động | Điểm cần đánh giá | Chủ trì |
| --- | --- | --- |
| Sàn — đơn hàng | Quyền và mục đích giao hàng/chứng từ, dữ liệu hai người | Product/Data Owner + Privacy |
| C — vận chuyển | Vai trò, căn cứ, dữ liệu giao nhận, retention | Vendor Management + Legal/Privacy |
| D — định tuyến | Subprocessor hay bên nhận độc lập, field và vị trí | C và tổ chức theo quan hệ được xác minh |
| SMS thông báo | Scope và trạng thái liên lạc | Engineering + Privacy |
| Xóa/sửa dữ liệu | Xác minh Bình, bản sao, ngoại lệ, kết quả per-system | Privacy Operations + Engineering + bên nhận |

### Điểm học tập

Không thể dùng một instruction “DELETE mọi dữ liệu trong đơn” vì đơn còn thông tin của An và có thể có nghĩa vụ giữ cụ thể. Đồng thời, không thể từ chối yêu cầu của Bình chỉ vì họ không có tài khoản. Quản trị tốt phải liên kết **vai trò đúng, quyền của nhiều chủ thể, dữ liệu tối thiểu và quy trình phối hợp đa bên**.

## 28. Case study C — Sử dụng nhà cung cấp AI cho ticket hỗ trợ

### Bối cảnh

Doanh nghiệp muốn dùng AI SaaS tóm tắt ticket chăm sóc khách hàng. Ticket có tên, email, mã đơn, thỉnh thoảng có nội dung sức khỏe, thông tin người thứ ba hoặc ảnh đính kèm. Nhà cung cấp AI nói dữ liệu “được bảo mật”, nhưng điều khoản mặc định có thể cho dùng request để cải thiện dịch vụ.

### 28.1. Các rủi ro đặc thù

| Rủi ro | Câu hỏi cần xử lý |
| --- | --- |
| Dữ liệu vượt nhu cầu | Có cần gửi nguyên ticket, ảnh, địa chỉ và thông tin người khác không? |
| Mục đích của vendor | Có dùng input/output để huấn luyện hoặc phân tích cho chính vendor không? |
| Model/feature data | Có lưu embedding, prompt, response và dữ liệu dẫn xuất không? |
| Subprocessor | Model hosting, logging, support truy cập ở đâu? |
| Sai lệch output | Kết quả có gán nhầm thông tin về khách hoặc tiết lộ ticket khác không? |
| Quyền/xóa | Có tìm và xóa prompt, input, output và bản sao theo subject khi cần không? |
| Sự cố | Vendor có cung cấp timeline, scope và evidence không? |
| Thay đổi model | Model provider và chính sách giữ dữ liệu có thể đổi không? |

### 28.2. Những lựa chọn giảm rủi ro

- Chỉ gửi phần văn bản cần tóm tắt sau khi loại bỏ/che dữ liệu thừa phù hợp.
- Hạn chế loại ticket nhạy cảm hoặc không dùng vendor nếu chưa có biện pháp đủ.
- Đánh giá vai trò và điều khoản sử dụng dữ liệu cho training, không mặc định “zero retention”.
- Kiểm tra log, prompt history, subprocessor và khả năng xóa/trả dữ liệu.
- Có quyền dừng tích hợp nếu vendor đổi điều khoản, model hoặc nơi lưu.
- Kiểm thử không đưa dữ liệu của người khác vào response và không ghi raw ticket trong debug.

### 28.3. Điểm quyết định

Một vendor có thể đáp ứng yêu cầu bảo mật nhưng **chưa đáp ứng yêu cầu dữ liệu tối thiểu và mục đích**. Procurement không được chỉ nhìn chứng nhận; Privacy/Legal, Security và Product cần đánh giá thêm luồng thật và điều kiện xử lý, nhất là khi có dữ liệu nhạy cảm hoặc người không trực tiếp tương tác.

## 29. Mẫu vendor register theo hoạt động xử lý

Mẫu YAML mang tính minh họa, **không phải mẫu pháp lý bắt buộc** và không chứa dữ liệu khách hàng thật. Phần approval để trạng thái pending cho đến khi người có thẩm quyền xem.

~~~yaml
vendor_id: "VEN-DEMO-EMAIL-01"
vendor_name: "Demo Notification Provider"
business_owner: "Customer Communications"
vendor_manager: "Procurement Operations"
privacy_owner: "Privacy Office"
security_owner: "Security Engineering"
contract:
  master_agreement_ref: "contract-demo-01"
  dpa_ref: "dpa-demo-01"
  current_status: "UNDER_REVIEW"
  termination_plan_ref: "offboard-demo-01"
activities:
  - activity_id: "ACT-NOTIFY-01"
    description: "Gửi thông báo học tập theo sự kiện"
    purpose_id: "P-COURSE-NOTIFY"
    role_review: "pending_privacy_confirmation"
    subject_groups:
      - "registered_learners"
    dataset_refs:
      - "DS-COURSE-NOTIFICATION"
    permitted_fields:
      - "contact_address"
      - "template_ref"
      - "course_ref"
    prohibited_fields:
      - "full_learning_history"
      - "government_id"
    recipient_scope:
      - "approved_tenant_for_notifications"
    data_flow_ref: "flow-demo-001"
    jurisdiction_review_ref: "pending"
    retention_ref: "pending_legal_privacy_review"
    rights_support:
      access: "supported_with_instruction"
      rectify: "supported_with_instruction"
      erase: "supported_with_instruction"
      restriction: "requires_scope_review"
    approval:
      status: "PENDING"
      approved_scope: []
subprocessors:
  register_ref: "subprocessor-demo-index"
  last_checked: "2026-11-30"
security_review:
  risk_tier: "TO_BE_DETERMINED"
  evidence_refs: []
  open_findings: []
controls:
  server_side_recipient_allowlist: true
  field_level_export_contract: true
  tenant_specific_credentials: true
  minimal_audit_logging: true
  monitored_retention_and_deletion: "pending_test"
operations:
  dsar_contact_ref: "approved-vendor-support-channel"
  incident_channel_ref: "approved-security-contact"
  escalation_owner: "Vendor Management"
  last_review_at: "2026-11-30"
  next_review_at: "set_by_approved_risk_tier"
change_triggers:
  - "new_processing_purpose"
  - "new_data_field"
  - "new_subprocessor"
  - "cross_border_change"
  - "incident"
  - "contract_or_training_policy_change"
offboarding:
  data_return_plan: "pending"
  deletion_and_backup_evidence: "pending"
  credential_revocation: "pending"
~~~

### Cách sử dụng

Mỗi hoạt động có ID, mục đích, role, dataset, phạm vi trường và trạng thái phê duyệt riêng. Nếu cùng vendor được dùng cho quảng cáo hoặc AI, phải thêm **activity mới** và đánh giá điều kiện tương ứng; không biến một vendor record thành giấy phép dùng mọi dữ liệu.

### Cảnh báo về dữ liệu trong hồ sơ

Không đưa tên, email, số điện thoại hoặc tài liệu nhận dạng của người dùng vào vendor register. Nếu cần kiểm tra yêu cầu quyền cụ thể, ghi case reference và liên kết đến hồ sơ được phân quyền. Hồ sơ vendor cũng cần chính sách truy cập và thời hạn lưu riêng.

## 30. Mẫu yêu cầu thay đổi hoạt động của nhà cung cấp

Trong quản trị chính sách, một trong những rủi ro lớn nhất là **scope drift**: vendor hoặc nội bộ thay đổi tính năng nhưng các phê duyệt cũ không được đánh giá lại.

### Change request minh họa

~~~yaml
change_id: "VCH-DEMO-023"
vendor_id: "VEN-DEMO-EMAIL-01"
activity_id: "ACT-NOTIFY-01"
change_type: "ADD_ANALYTICS_FIELD"
requested_by_role: "Product Owner"
requested_at: "2026-11-30"
description: "Thêm chỉ số mở email theo từng học viên"
data_change:
  fields_added:
    - "learner_tracking_reference"
    - "open_event_timestamp"
  new_subject_groups: []
  downstream_recipients: "to_be_verified"
purpose_review:
  existing_purpose_id: "P-COURSE-NOTIFY"
  proposed_purpose_id: "P-NOTIFY-ANALYTICS"
  privacy_approval: "PENDING"
risk_review:
  classification: "PENDING"
  reassessment_required: true
required_checks:
  - "purpose_and_legal_conditions"
  - "field_and_recipient_minimization"
  - "sdk_and_vendor_data_flow"
  - "retention_and_subject_rights"
  - "cross_border_or_subprocessor_implications"
  - "negative_and_regression_tests"
release_gate:
  live_personal_data_allowed: false
  exception_reference: null
owners:
  business: "Learning Product"
  privacy: "Privacy Office"
  security: "Security Engineering"
  implementation: "Data Platform"
outcome:
  decision: "PENDING"
  evidence_refs: []
~~~

### Quy trình thay đổi sáu bước

1. Nêu thay đổi chính xác và so sánh với phạm vi đã được phê duyệt.
2. Xác định mục đích mới hay chỉ là phương thức kỹ thuật khác trong phạm vi cũ.
3. Đánh giá lại loại dữ liệu, chủ thể, subprocessor, địa điểm, retention và quyền.
4. Rà soát hợp đồng, thông báo và điều kiện pháp lý khi cần.
5. Triển khai trong phạm vi đã được duyệt, có test và giám sát.
6. Ghi phiên bản, kết quả, người phê duyệt và kế hoạch rollback/offboarding.

**Không dùng việc đã bật tính năng trong môi trường thử có dữ liệu thật** như bằng chứng để phê duyệt hồi tố. Nếu cần thử trước, dùng dữ liệu giả lập trong môi trường có kiểm soát.

## 31. Quản trị rủi ro còn lại và quyết định ngoại lệ

Không có vendor nào hoàn toàn không có rủi ro. Quản trị cần phân biệt **rủi ro có thể giảm bằng kiểm soát**, **điều kiện pháp lý bắt buộc**, và **điểm chưa có bằng chứng**.

### 31.1. Các tình huống cần dừng hoặc chuyển cấp ngay

| Dấu hiệu | Vì sao quan trọng | Cách ứng xử |
| --- | --- | --- |
| Vendor không công bố mục đích dùng dữ liệu | Không thể xác định phạm vi/chấp nhận rủi ro | Yêu cầu làm rõ; chưa cung cấp dữ liệu thật ngoài điều kiện |
| Vendor muốn training trên toàn bộ dữ liệu đầu vào | Có thể là mục đích độc lập ngoài phạm vi | Privacy/Legal review, thương lượng giới hạn hoặc chọn phương án khác |
| Không xác định được subprocessor | Không biết chuỗi bên nhận và nơi xử lý | Đánh giá lại, yêu cầu bằng chứng và điều kiện thay đổi |
| Vendor từ chối mọi cơ chế quyền chủ thể | Có thể không thể thực hiện nghĩa vụ liên quan | Xác minh luật/role, tìm giải pháp khác hoặc không triển khai |
| Không có phương án xóa/trả dữ liệu khi kết thúc | Dữ liệu có thể bị giữ quá mức | Yêu cầu cam kết/giải pháp kỹ thuật trước ký |
| API có lỗi nhầm tenant hoặc xuất quá nhiều trường | Nguy cơ lộ dữ liệu ngoài phạm vi | Chặn tích hợp nguy hiểm và yêu cầu khắc phục/test lại |
| Chính sách vendor thay đổi mà không thông báo | Scope drift không được kiểm soát | Đưa yêu cầu thay đổi và review vào hợp đồng/vận hành |
| Vendor báo lỗi nhưng không có owner hoặc evidence | Không thể xác định và khắc phục tác động | Escalation; có thể tạm hạn chế dữ liệu mới theo quyết định |
| Có dữ liệu nhạy cảm hoặc trẻ em ngoài phương án ban đầu | Rủi ro và điều kiện thay đổi lớn | Review phạm vi, PIA/DPIA nếu cần, điều chỉnh kiểm soát |
| Vendor chuyển dữ liệu sang nơi chưa được xem xét | Có thể thay đổi nghĩa vụ chuyển dữ liệu | Dừng/giới hạn luồng liên quan và Legal/Privacy đánh giá |

### 31.2. Cơ chế chấp nhận rủi ro

Một quyết định chấp nhận rủi ro phải cho biết:

- **Rủi ro cụ thể:** điều gì có thể xảy ra đối với ai và dữ liệu nào?
- **Bằng chứng:** phát hiện từ test, thẩm định, incident hay thiếu thông tin?
- **Biện pháp bù trừ:** giảm field, hạn chế quyền, tạm không dùng tính năng hoặc giám sát.
- **Phạm vi:** vendor, activity, purpose, nhóm dữ liệu, bên nhận.
- **Người có quyền quyết định:** chức danh và thẩm quyền được xác định.
- **Thời hạn:** mốc review lại hoặc điều kiện tự hết hiệu lực.
- **Theo dõi:** owner và hành động phải hoàn thành.
- **Luật áp dụng:** nghĩa vụ bắt buộc **không được miễn** chỉ bởi một chữ ký chấp nhận rủi ro.

### 31.3. Kết hợp với đánh giá tác động quyền riêng tư

Khi một hoạt động có rủi ro cao do quy mô, loại dữ liệu, công nghệ, profiling hoặc ảnh hưởng tới nhóm dễ bị tổn thương, tổ chức có thể cần **PIA/DPIA hoặc đánh giá khác theo chế độ áp dụng**. Vendor phải cung cấp data flow, security controls, subprocessor, retention, nguồn/đầu ra AI và bằng chứng cần thiết; Privacy/Legal phối hợp người có thẩm quyền quyết định yêu cầu thủ tục.

**Không nhầm:** DPA và chứng nhận security không tự thay PIA/DPIA hoặc kết luận tính cần thiết của mục đích.

## 32. Kiểm thử lời hứa của nhà cung cấp trước và sau triển khai

Mỗi cam kết quan trọng cần có **tiêu chí nghiệm thu**. Có thể thực hiện bằng test API, quan sát traffic, review cấu hình, diễn tập hoặc lấy bằng chứng vendor, tùy mức rủi ro và quyền kiểm tra.

| Test | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T-01 | SDK chưa đủ điều kiện hoạt động cho một mục đích | Không thu/gửi dữ liệu cho mục đích đó |
| T-02 | Event chứa trường không nằm trong hợp đồng dữ liệu | Trường bị chặn và không xuất hiện tại vendor |
| T-03 | User A cố lấy dữ liệu User B | Không trả, không làm lộ sự tồn tại của record trái quyền |
| T-04 | Tenant A dùng ID của Tenant B | Không truy cập hoặc xuất dữ liệu nhầm tenant |
| T-05 | Vendor endpoint thay đổi | Endpoint chưa duyệt không nhận dữ liệu thật |
| T-06 | User rút lựa chọn dùng cho marketing | Job/consumer/vendor không xử lý tiếp trái phạm vi |
| T-07 | Event cũ tới sau trạng thái mới | Không khôi phục lựa chọn hoặc hồ sơ đã bị hạn chế |
| T-08 | Vendor báo ACK cho lệnh xóa | Case không tự chuyển thành VERIFIED |
| T-09 | Vendor xử lý một phần, subprocessor lỗi | Ghi PARTIAL, escalation và bằng chứng còn mở |
| T-10 | Yêu cầu truy cập có record nhiều người | Bản xuất không lộ dữ liệu của người khác ngoài điều kiện |
| T-11 | Xóa record ở kho chính | Kiểm tra index/cache/warehouse và job tái tạo |
| T-12 | Backup khôi phục snapshot cũ | Không tái kích hoạt dữ liệu đã phải xóa/hạn chế trước xử lý |
| T-13 | Token vendor hết hạn hoặc bị thu hồi | Không truy cập hoặc đẩy dữ liệu qua kênh thay thế không được duyệt |
| T-14 | Vendor báo sự cố | Đầu mối tiếp nhận, escalation và bằng chứng xuất hiện đúng kênh |
| T-15 | SDK hoặc model được nâng phiên bản | Regression test phát hiện field/recipient/retention thay đổi |
| T-16 | Offboarding vendor cũ | Dừng luồng, thu hồi credential, có evidence trả/xóa/bản sao |
| T-17 | Nhân viên vendor yêu cầu hỗ trợ trên môi trường thật | Không có quyền admin mặc định; truy cập có scope/owner/thời hạn |
| T-18 | Log chứa payload canary mô phỏng | Không xuất hiện trong log trái chính sách |

### Cách chứng minh một điều **không xảy ra**

Nếu test yêu cầu “không gửi dữ liệu trước consent”, thiếu một dòng log ở backend **không đủ**. Kiểm tra network phía client, SDK initialization, API gateway, queue và endpoint vendor trong phạm vi có thể quan sát. Ghi lại điểm chưa thể xác minh; không chuyển nó thành PASS chỉ vì không có bằng chứng lỗi.

### Đánh giá sau thay đổi

Những kiểm thử phụ thuộc field, SDK, purpose, quyền hoặc backend vendor phải chạy lại sau thay đổi liên quan. Đừng suy ra việc test một phiên bản vào năm trước vẫn bảo đảm phiên bản mới không thu thêm dữ liệu.

### Kiểm thử cần an toàn

Sử dụng dữ liệu giả, account/tenant thử và môi trường được phê duyệt. Không gửi dữ liệu cá nhân thật cho nhà cung cấp chưa được đánh giá chỉ để quan sát cách họ lưu, cũng không tạo sự cố production để đo quy trình phản ứng.

## 33. Bài tập tình huống

### Bài tập A — SaaS quản lý khách hàng cần triển khai gấp

Business Owner muốn dùng CRM SaaS ngay ngày mai, tải danh sách 50.000 khách gồm email, điện thoại, lịch sử mua, ghi chú hỗ trợ và ngày sinh. Vendor gửi báo cáo chứng nhận bảo mật nhưng chưa có danh sách subprocessor và chính sách xóa backup.

**Yêu cầu:**

1. Đề xuất mức rủi ro sơ bộ và nêu yếu tố ảnh hưởng.
2. Xác định những dữ liệu thực sự cần cho mục đích được mô tả.
3. Lập năm câu hỏi due diligence ưu tiên cao.
4. Viết quyết định **APPROVED_FOR_SCOPE, CONDITIONALLY_APPROVED, PENDING hoặc REJECTED** cùng điều kiện minh họa.
5. Phân định trách nhiệm Business Owner, Security, Privacy/Legal và Procurement.

**Gợi ý:** Danh tiếng vendor không thay danh sách bên nhận hoặc quyền chủ thể. Có thể giảm tập trường và kiểm thử với dữ liệu giả, nhưng không được nạp dữ liệu thật khi những điều kiện quan trọng chưa được giải quyết.

### Bài tập B — Nhà cung cấp email thêm subprocessor

Nhà cung cấp email A thông báo từ tháng tới sẽ dùng dịch vụ B để phân tích hiệu quả gửi tin tại một khu vực mới. Hợp đồng cũ chỉ mô tả gửi email và lưu trạng thái giao nhận.

**Yêu cầu:** Lập change request gồm activity, dữ liệu có thể đi tiếp, role, địa điểm, mục đích, trường bổ sung, yêu cầu hợp đồng và điều kiện phê duyệt. Nêu kênh thông báo tới người dùng nếu có yêu cầu tương ứng sau đánh giá.

**Gợi ý:** Không chỉ thêm tên B vào register. Phải đánh giá cả mục đích phân tích, điều kiện chuyển dữ liệu, loại field, retention và quyền với dữ liệu đã chia sẻ.

### Bài tập C — Bên nhận từ chối xóa dữ liệu

Một người dùng yêu cầu xóa hồ sơ quảng cáo. Processor A xác nhận đã xóa contact ở database, nhưng subprocessor B giữ dữ liệu log và bản snapshot. A trả lời rằng “vì bảo mật nên chúng tôi không thể xóa bất kỳ log nào”.

**Yêu cầu:**

1. Phân biệt dữ liệu nào có thể thuộc retention hợp lệ và dữ liệu nào cần review.
2. Yêu cầu A cung cấp những bằng chứng và lý do cụ thể nào?
3. Xác định trạng thái DSAR khi mới biết kho chính đã xóa.
4. Đề xuất escalation theo DPA và hạn pháp luật áp dụng.
5. Mô tả nguyên tắc phản hồi trung thực cho người dùng.

**Gợi ý:** Không tự xóa toàn bộ log phục vụ nghĩa vụ hợp lệ; cũng không chấp nhận giữ vô hạn mọi bản sao chỉ vì gắn nhãn “security”. Trạng thái ACK/EXECUTED không thay VERIFIED.

### Bài tập D — Đổi nhà cung cấp AI tóm tắt ticket

Công ty đã dùng nhà cung cấp AI X cho ticket hỗ trợ và chuyển sang Y. X vẫn giữ prompt lịch sử, output, embeddings và log; Y muốn nhận toàn bộ ticket production để thiết lập ngữ cảnh. Một vài ticket có dữ liệu của người không phải khách hàng trực tiếp.

**Yêu cầu:** Lập kế hoạch offboarding X và onboarding Y: mục đích, trường tối thiểu, điều kiện, vai trò, dữ liệu dẫn xuất, quyền chủ thể, backup, hợp đồng, nơi xử lý và kiểm thử. Phân biệt phần phải giữ theo nghĩa vụ hợp lệ với phần không cần chuyển.

**Gợi ý:** Migration không phải lý do sao chép tất cả lịch sử sang Y. Kiểm tra việc X đã thực sự xử lý dữ liệu cũ, Y có được dùng đầu vào để training không và ai quyết định kết luận.

### Bài tập E — Người nhận hàng không có tài khoản

Người mua An tạo đơn giao cho Bình. Bình yêu cầu truy cập/xóa số điện thoại của mình. Đơn vị vận chuyển có thể là bên kiểm soát độc lập với một số hoạt động; một đơn vị SMS khác xử lý theo chỉ dẫn của sàn.

**Yêu cầu:** Xác định quan hệ và quyền của các chủ thể, điểm nhận yêu cầu, phương án xác minh không thu thừa, hoạt động cần chuyển tới từng bên, các ngoại lệ cần review và cách bảo vệ dữ liệu của An.

**Gợi ý:** Không từ chối vì Bình không có tài khoản và không gửi toàn bộ thông tin đơn hàng cho Bình. Vai trò từng bên được xác định theo activity thực tế.

### Bài tập F — Vendor vẫn được dùng dù đã hết phê duyệt

Một đội nội bộ tiếp tục gửi sự kiện tới vendor từng được đánh giá ba năm trước. Từ đó vendor đã thêm SDK, đổi nơi lưu, dùng dữ liệu cho model và tăng quyền nhân viên hỗ trợ.

**Yêu cầu:** Thiết kế một đợt reassessment: những thay đổi nào phải xác minh, test nào có thể phát hiện drift, ai có quyền tạm chặn data egress, những hồ sơ nào phải cập nhật và điều kiện để tiếp tục.

**Gợi ý:** “Đã được duyệt trước đây” không tự bao trùm các activity và nơi nhận mới. Dùng vendor register theo activity, so policy với dữ liệu thực tế và kiểm tra quyền quyết định rủi ro.

### Tự đánh giá bài tập

| Tiêu chí | Đạt yêu cầu khi |
| --- | --- |
| Nhu cầu và tối thiểu hóa | Giải thích được vì sao từng nhóm dữ liệu cần hoặc không cần gửi |
| Role và trách nhiệm | Phân biệt processor/subprocessor/controller độc lập và RACI |
| Chính sách và hợp đồng | Gắn được quyết định với purpose, dữ liệu, DPA/điều kiện phù hợp |
| Kiểm soát và test | Có test network/API/rights, tránh tin vendor statement một chiều |
| Vòng đời | Xử lý được thay đổi, incident, retention, xóa, backup, offboarding |
| Evidence và owner | Biết phần đã/chưa xác minh, quyết định và người phê duyệt |

Với mỗi tiêu chí, có thể chấm 0 = chưa làm, 1 = có ý nhưng chưa kiểm chứng, 2 = có mô tả và bằng chứng/owner phù hợp. Thang điểm chỉ phục vụ tự học, không phải kết luận tuân thủ pháp lý.

## 34. Nhịp vận hành của đội quản trị nhà cung cấp

### Theo yêu cầu mới

Procurement/Business Owner kích hoạt screening ngay khi lựa chọn một vendor hoặc tính năng SaaS mới. Privacy, Security và Data xem hoạt động thực tế trước khi dữ liệu cá nhân rời hệ thống. Một vendor cần đủ người sở hữu để **không mất trách nhiệm khi nhân viên mua dịch vụ đổi vai trò**.

### Trong mỗi đợt phát hành/thay đổi

Product/Engineering so các field, SDK, API, model, endpoint và vùng dữ liệu mới với activity được duyệt. Mọi thay đổi có thể ảnh hưởng mục đích, chủ thể, bên nhận, retention hoặc quyền phải qua đường review tương ứng. Không dùng “chỉ đổi vendor SDK minor version” làm căn cứ bỏ test.

### Theo chu kỳ

Vendor Management xem hợp đồng, subprocessor, chứng cứ và lịch review. Security xem control, findings, kết quả test. Privacy/Legal xem thay đổi hoạt động, nghĩa vụ và quyền. Business Owner xác nhận mục đích còn cần thiết; những dịch vụ không còn phục vụ mục đích phải kích hoạt kế hoạch rời.

### Khi có sự cố hoặc yêu cầu quyền

Case có owner, mốc, phạm vi, cách trao đổi an toàn, escalation và kết quả VERIFIED nếu có thể. Bộ phận chủ trì không được kết luận thay thẩm quyền của Privacy/Legal về nghĩa vụ pháp lý hoặc thay Engineering về kết quả kỹ thuật.

### Khi kết thúc hoặc không gia hạn

Offboarding được khởi động trước thời điểm ngắt hợp đồng đủ để xử lý dữ liệu còn lại, quyền truy cập và các yêu cầu chủ thể đang mở. Chưa có bằng chứng hoàn tất phải được ghi là rủi ro còn mở, không xóa khỏi vendor register ngay.

## 35. Checklist quản trị nhà cung cấp trước khi xử lý dữ liệu thật

### Chính sách và trách nhiệm

- [ ] Nhà cung cấp có Business Owner, Vendor Manager và đầu mối Privacy/Security.
- [ ] Có purpose/activity cụ thể, business justification và lựa chọn giảm dữ liệu.
- [ ] Vai trò pháp lý theo từng hoạt động đã được đánh giá; không dựa chỉ trên nhãn vendor.
- [ ] Có phân tầng rủi ro, quyết định được phê duyệt theo thẩm quyền và các gap được xử lý.
- [ ] Chính sách/tài liệu yêu cầu có phiên bản, ngày review và trigger đánh giá lại.

### Dữ liệu và vòng đời

- [ ] Dataset, field, nhóm chủ thể, độ chính xác và tần suất đã được ghi trong data inventory.
- [ ] Data flow cho biết nguồn, vendor, subprocessor, vùng truy cập/lưu trữ và nơi bản sao.
- [ ] Mỗi mục đích mới (quảng cáo, analytics, AI training) có review độc lập tương ứng.
- [ ] Có phương án giới hạn payload, log, dữ liệu thử và dữ liệu dẫn xuất.
- [ ] Retention, xóa/trả, backup, restore và ngoại lệ hợp lệ đã được xem xét.
- [ ] Có kế hoạch xử lý quyền của chủ thể, kể cả người không có tài khoản hoặc dữ liệu nhiều người.

### Hợp đồng và pháp lý

- [ ] Hợp đồng/DPA hoặc cơ chế phù hợp phản ánh vai trò, mục đích, điều kiện, bảo mật và quyền.
- [ ] Điều kiện sử dụng/thay đổi subprocessor và thông báo được ghi rõ.
- [ ] Chuyển dữ liệu hoặc truy cập xuyên biên giới đã được Privacy/Legal xem theo chế độ áp dụng.
- [ ] Có kênh nhận/sửa/xóa theo instruction, SLA/escalation và kiểm chứng kết quả.
- [ ] Quy trình sự cố, quyền audit, bằng chứng và trách nhiệm chấm dứt đã được thỏa thuận.

### Kỹ thuật và vận hành

- [ ] Có tenant/subject/recipient authorization, credential theo phạm vi nhỏ nhất.
- [ ] Có field allowlist và kiểm tra SDK/API thực tế trước khi bật.
- [ ] Không fail-open đối với xử lý phụ chưa đủ điều kiện.
- [ ] Log, tracing, backup và support không chứa dữ liệu ngoài phạm vi cần thiết.
- [ ] Đã thử negative tests cho wrong tenant, sai chủ thể, field dư, stale consent và vendor timeout.
- [ ] Phân biệt SENT/ACK/EXECUTED/VERIFIED, có owner với case chưa hoàn tất.
- [ ] Có monitoring drift, incident escalation, kỳ review và điều kiện tạm dừng vendor.
- [ ] Có offboarding plan với thu hồi quyền, trả/xóa dữ liệu và bản sao downstream.

### Điều kiện đóng review

Một người chưa tham gia đánh giá có thể lần theo:

**Business need → purpose/condition → subject/dataset → vendor role → recipients/subprocessors → contract/risk approval → technical controls → observed processing → retention/rights → incident/change monitoring → offboarding evidence**.

Nếu không biết dữ liệu đi đâu hoặc ai chịu trách nhiệm, hãy ghi **điểm chưa xác minh** thay vì tự đánh dấu PASS.

## 36. Câu hỏi tự kiểm tra cuối bài

1. Vì sao một vendor “được phê duyệt” vẫn có thể cần review khi triển khai một mục đích mới?
2. Vendor, recipient, processor, subprocessor và controller độc lập khác nhau ở điểm nào?
3. Một nhà cung cấp có thể đồng thời có nhiều vai trò theo từng hoạt động không?
4. DPA và NDA giải quyết những vấn đề khác nhau như thế nào?
5. Những thông tin nào cần có trong vendor register ngoài tên và ngày hết hợp đồng?
6. Vì sao chỉ điểm bảo mật cao không đủ để phê duyệt một SDK thu dữ liệu trẻ em?
7. Subprocessor mới có thể làm thay đổi những nhóm rủi ro nào?
8. Nhân viên vendor ở quốc gia khác truy cập từ xa có cần được xem xét trong data flow không?
9. Mã hóa dữ liệu có chứng minh việc chia sẻ đúng mục đích không?
10. Vì sao SDK analytics cần được kiểm tra payload thực, không chỉ tài liệu giới thiệu?
11. Khi người dùng rút lựa chọn marketing, những hệ thống bên ngoài nào có thể cần xử lý?
12. ACK từ vendor cho yêu cầu xóa có đủ để đóng DSAR không?
13. Vendor giữ log vì “compliance” có thể là lý do giữ mọi dữ liệu vô hạn không?
14. Chính sách offboarding phải xét những nguồn và bản sao nào?
15. Khi backup được restore, điều gì ngăn dữ liệu đã xử lý xóa được đưa lại vào hoạt động mới?
16. Vendor thay đổi mục đích dùng input AI thì quy trình nào phải được kích hoạt?
17. Khi sự cố xảy ra, Security và Privacy/Legal có trách nhiệm khác nhau thế nào?
18. Những tiêu chí nào giúp phân tầng vendor theo rủi ro thực tế?
19. Có thể dùng chứng nhận security để thay hoàn toàn assessment mục đích và quyền không?
20. Một ngoại lệ rủi ro cần owner, phạm vi và ngày review vì sao?
21. Event-driven review khác periodic review ở điểm nào?
22. Làm thế nào test rằng không có data egress ngoài phạm vi được duyệt?
23. Nếu vendor từ chối cung cấp danh sách subprocessor, có thể suy ra điều gì và không thể suy ra điều gì?
24. Vì sao hồ sơ audit và vendor register cũng cần tối thiểu hóa và phân quyền?

**Gợi ý trả lời:** Quản trị nhà cung cấp gắn với activity và mục đích, không phải giấy phép vĩnh viễn theo tên vendor. Cần phân vai đúng, kiểm soát dữ liệu/recipient/subprocessor, kết hợp thẩm định và hợp đồng với việc quan sát hệ thống thực tế. Hỗ trợ quyền chủ thể đòi kết quả được xác minh, retention và xóa xuyên bản sao, có xử lý ngoại lệ đúng luật. Khi vendor thay đổi, rủi ro và phê duyệt phải được đánh giá lại. Bằng chứng audit phải đủ để giải trình nhưng không lưu thêm PII thừa.

## 37. Tài liệu tham khảo và giới hạn sử dụng

1. **Regulation (EU) 2016/679 (GDPR)** — đặc biệt các điều về nguyên tắc xử lý, trách nhiệm bên kiểm soát, bên xử lý, bảo mật, quyền chủ thể và chuyển dữ liệu; tham khảo Điều 5, 24–28, 32, Chương III và Chương V theo trường hợp: [Văn bản GDPR tại EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
2. **European Data Protection Board (EDPB)** — hướng dẫn phân biệt controller/processor trong GDPR, hữu ích khi đánh giá vai trò theo hoạt động: [Guidelines 07/2020](https://www.edpb.europa.eu/our-work-tools/our-documents/guidelines/guidelines-072020-concepts-controller-and-processor-gdpr_en).
3. **NIST Privacy Framework** — khuôn khổ quản lý rủi ro quyền riêng tư, có thể dùng để kết nối danh mục xử lý, kiểm soát, quản trị và cải tiến: [NIST Privacy Framework](https://www.nist.gov/privacy-framework).
4. **NIST Cybersecurity Framework** — tham khảo cho quản trị rủi ro bảo mật, phát hiện, phản hồi và phục hồi có liên quan tới bên thứ ba: [NIST Cybersecurity Framework](https://www.nist.gov/cyberframework).
5. **Việt Nam — Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15** và văn bản hướng dẫn liên quan, trong đó có **Nghị định 356/2025/NĐ-CP**: cần đọc bản có hiệu lực và các quy định chuyên ngành, xác định đúng vai trò, điều kiện xử lý, chuyển dữ liệu, quyền của chủ thể và nghĩa vụ của từng bên. Tham khảo: [Công báo Chính phủ](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578.htm), [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=216387&pageid=27160).
6. **OWASP Cheat Sheet Series** — gợi ý thực hành kỹ thuật về kiểm soát truy cập, logging, xử lý lỗi và bảo vệ API: [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org/).

**Cách đọc:** Văn bản pháp luật và hướng dẫn chính thức là nguồn để kiểm tra điều kiện áp dụng; khung NIST/OWASP hỗ trợ kiểm soát kỹ thuật. Không tự coi một tiêu chuẩn bảo mật là đủ chứng minh tính hợp pháp của hoạt động xử lý. Các biểu mẫu, tier, SLA và ví dụ trong bài là đề xuất học tập, không phải nghĩa vụ định lượng chung áp dụng cho mọi tổ chức.

## 38. Ghi nhớ và áp dụng

**Quản trị nhà cung cấp là quản trị một quan hệ xử lý dữ liệu trong suốt vòng đời, chứ không chỉ quản trị hợp đồng hoặc điểm số bảo mật.** Tổ chức phải biết nhà cung cấp đang làm gì với dữ liệu của ai, cho mục đích nào, dưới vai trò và điều kiện nào, có những bên nhận tiếp theo nào, được kiểm soát và xác minh ra sao, và điều gì xảy ra khi hoạt động thay đổi hoặc kết thúc.

Trong dự án tiếp theo, hãy chọn **một dịch vụ bên ngoài có khả năng tiếp cận dữ liệu cá nhân**, lập **vendor register theo activity**, vẽ **data flow đến ít nhất một bên nhận phụ hoặc bản sao**, phân tầng rủi ro, viết **năm yêu cầu kiểm soát có thể kiểm thử**, mô phỏng **một yêu cầu quyền chủ thể và một thay đổi vendor**, rồi soạn **kế hoạch offboarding có bằng chứng**. Khi mỗi quyết định đều có owner, mỗi luồng dữ liệu có phạm vi rõ và những điểm chưa xác minh không bị che giấu, bạn đã chuyển nguyên tắc *Privacy by Design* thành năng lực **quản trị nhà cung cấp có trách nhiệm và kiểm chứng được**.
