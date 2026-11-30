# NIST Privacy Framework

> **Chương:** Framework và tiêu chuẩn  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích mục đích, phạm vi, tính chất tự nguyện và cấu trúc của **NIST Privacy Framework**.
2. Mô tả năm Function trong Privacy Framework 1.0: **Identify-P, Govern-P, Control-P, Communicate-P và Protect-P**.
3. Sử dụng **Current Profile, Target Profile và Implementation Tiers** để mô tả trạng thái hiện tại, mục tiêu và mức độ trưởng thành của hoạt động quản trị rủi ro quyền riêng tư.
4. Ánh xạ hoạt động xử lý dữ liệu cá nhân vào Core, Categories và Subcategories, đồng thời xác định tiêu chí, owner và bằng chứng phù hợp.
5. Kết hợp Privacy Framework với quản trị rủi ro doanh nghiệp, cybersecurity, DPIA/PIA và các yêu cầu pháp luật áp dụng mà không nhầm framework với luật hay chứng nhận.
6. Xây dựng lộ trình áp dụng theo rủi ro, ưu tiên tác động đến cá nhân và kiểm chứng hiệu quả kiểm soát trong toàn bộ vòng đời dữ liệu.

## 1. NIST Privacy Framework là gì?

**NIST Privacy Framework (PF)** là một công cụ tự nguyện giúp tổ chức nhận diện và quản lý **rủi ro quyền riêng tư phát sinh từ hoạt động xử lý dữ liệu**. Framework được xây dựng theo cách tiếp cận quản trị rủi ro ở cấp doanh nghiệp để các nhóm lãnh đạo, pháp chế, quyền riêng tư, sản phẩm, dữ liệu, kỹ thuật và an ninh có thể cùng thảo luận về tác động đối với cá nhân.

Điểm quan trọng là Privacy Framework không chỉ hỏi hệ thống có bị tấn công hay dữ liệu có bị đánh cắp không. Nó còn giúp tổ chức xem xét việc thu thập, sử dụng, liên kết, suy luận, lưu giữ, chia sẻ và xóa dữ liệu có thể khiến một cá nhân **mất quyền kiểm soát, bị giám sát, bị đối xử bất công, mất cơ hội hoặc chịu tổn hại** như thế nào.

Ví dụ, một ứng dụng có mã hóa mạnh và không có sự cố xâm nhập vẫn có thể tạo rủi ro quyền riêng tư nếu thu vị trí chính xác liên tục trong khi chỉ cần vị trí gần đúng để tìm cửa hàng. Privacy Framework giúp tổ chức mô tả hoạt động xử lý, hiểu nhu cầu của cá nhân, quyết định cách kiểm soát dữ liệu và truyền đạt lựa chọn phù hợp.

### 1.1. Phiên bản và trạng thái tài liệu

Tại thời điểm biên soạn bài học (**30/11/2026**), NIST đang công bố **Privacy Framework Version 1.0 (tháng 01/2020)** và trang dự án **Privacy Framework 1.1** vẫn ghi bản cuối là “Coming soon”. NIST đã phát hành **Initial Public Draft (IPD) của Version 1.1 ngày 14/04/2025**; thời hạn nhận góp ý công khai kết thúc ngày 13/06/2025. Vì vậy:

- Bài học này sử dụng **cấu trúc Version 1.0** làm nền tảng chính để giải thích Core, Profiles và Tiers.
- Version 1.1 IPD là **bản dự thảo để tham khảo xu hướng cập nhật**, không được trình bày như một phiên bản cuối đã ban hành.
- Khi triển khai thực tế, cần kiểm tra lại trang NIST để xác định phiên bản, tài liệu hỗ trợ và mapping mới nhất tại thời điểm áp dụng.

NIST mô tả Privacy Framework là công cụ tự nguyện, không có hiệu lực như một quy định pháp luật. Việc dùng framework không tự chứng minh tổ chức tuân thủ mọi luật dữ liệu cá nhân, cũng không tạo ra một chứng nhận “NIST Privacy Framework compliant” áp dụng chung.

Nguồn chính thức để đối chiếu phiên bản:

- NIST Privacy Framework: https://www.nist.gov/privacy-framework
- Dự án Privacy Framework 1.1: https://www.nist.gov/privacy-framework/new-projects/privacy-framework-version-11
- NIST Privacy Framework Version 1.0: https://www.nist.gov/privacy-framework/privacy-framework
- NIST Privacy Framework 1.1 Initial Public Draft (NIST CSWP 40): https://csrc.nist.gov/pubs/cswp/40/nist-privacy-framework-11/ipd

### 1.2. Framework giải quyết loại vấn đề nào?

| Vấn đề trong tổ chức | Cách Privacy Framework hỗ trợ |
| --- | --- |
| Không biết dữ liệu nào đang được xử lý ở đâu | Tạo inventory và mapping luồng dữ liệu, hệ thống, bên nhận và mục đích |
| Quyền riêng tư chỉ do một nhóm phụ trách | Thiết lập governance, owner, vai trò và cơ chế ra quyết định liên chức năng |
| Thu thập nhiều hơn nhu cầu | Đánh giá mục đích, mức cần thiết, kỳ vọng và lựa chọn của cá nhân |
| Không kiểm soát được vendor và bên xử lý | Xác định hệ sinh thái xử lý, luồng chia sẻ và rủi ro của bên thứ ba |
| Chính sách có nhưng không chứng minh được | Chuyển mục tiêu thành Categories/Subcategories, kiểm soát và bằng chứng |
| Người dùng không biết dữ liệu được dùng ra sao | Thiết kế hoạt động truyền đạt, thông báo và nhận thức phù hợp |
| Chỉ tập trung bảo vệ dữ liệu khỏi sự cố an ninh | Kết hợp kiểm soát bảo mật với quản lý rủi ro từ chính hoạt động xử lý |
| Không biết cải tiến theo thứ tự nào | So sánh Current Profile với Target Profile và ưu tiên khoảng trống |

## 2. Tư duy cốt lõi: rủi ro quyền riêng tư phát sinh từ xử lý dữ liệu

Privacy Framework được thiết kế để hỗ trợ tổ chức quản lý rủi ro quyền riêng tư trong khi vẫn phát triển sản phẩm và dịch vụ. Nó nhấn mạnh mối quan hệ giữa **hoạt động xử lý dữ liệu** và **hậu quả có thể xảy ra đối với cá nhân**.

Một cách mô tả rủi ro thực hành:

> **Dữ liệu và mục đích** → **hoạt động xử lý** → **điều kiện hoặc sự kiện rủi ro** → **cá nhân chịu tác động** → **hậu quả đối với quyền/lợi ích**.

Ví dụ:

> Ứng dụng thu thập vị trí chính xác của người dùng theo chu kỳ liên tục, liên kết với ID thiết bị và gửi sang nhà cung cấp analytics. Người dùng không có lựa chọn phù hợp để giới hạn theo dõi. Nhà cung cấp hoặc người có quyền truy cập có thể suy ra nơi ở, nơi làm việc và lịch trình riêng, dẫn đến mất quyền kiểm soát và nguy cơ an toàn.

Trong ví dụ trên, rủi ro không chỉ là “dữ liệu bị hack”. Việc theo dõi vượt nhu cầu đã có thể gây tác động ngay cả khi mọi request được truyền bằng TLS và không có truy cập trái phép.

### 2.1. Phân biệt privacy risk và cybersecurity risk

Hai loại rủi ro có liên quan nhưng không đồng nhất:

| Góc nhìn | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Cybersecurity risk** | Hệ thống, dữ liệu và dịch vụ có bị xâm phạm tính bí mật, toàn vẹn hoặc sẵn sàng không? | Kẻ tấn công lấy được database chứa hồ sơ khách hàng |
| **Privacy risk** | Cách dữ liệu được thu, dùng, liên kết, chia sẻ hoặc giữ có thể gây hậu quả gì cho cá nhân? | Hệ thống hợp lệ thu lịch sử vị trí quá chi tiết và dùng để phân loại hành vi |

Một sự cố rò rỉ thường tạo cả hai loại rủi ro. Nhưng một hệ thống an toàn về bảo mật vẫn có thể gây tác động quyền riêng tư qua thiết kế sản phẩm, mục đích xử lý hoặc quyết định tự động. Ngược lại, biện pháp quyền riêng tư như giảm dữ liệu, giới hạn thời hạn và tách mục đích có thể làm giảm cả hậu quả của một sự cố an ninh.

### 2.2. Quyền riêng tư không chỉ là bí mật dữ liệu

Khi đánh giá theo Privacy Framework, cần xem xét:

- **Khả năng tham gia và lựa chọn:** cá nhân có hiểu, lựa chọn và thay đổi quyết định được không?
- **Khả năng dự đoán:** dữ liệu được dùng theo cách mà người đó có thể hiểu và dự đoán hợp lý không?
- **Khả năng quản lý:** cá nhân và tổ chức có thể kiểm soát dữ liệu trong toàn bộ vòng đời không?
- **Tác động của suy luận:** mô hình có tạo ra thuộc tính hoặc kết luận mới ảnh hưởng đến cá nhân không?
- **Tính công bằng và cơ hội:** dữ liệu có dẫn đến kết quả bất lợi, kỳ thị hoặc thiếu khả năng kháng nghị không?

Đây là lý do chỉ kiểm tra quyền truy cập database hoặc mã hóa ổ đĩa không đủ để đánh giá toàn bộ privacy.

## 3. Cấu trúc Privacy Framework 1.0

Privacy Framework 1.0 có ba thành phần liên kết:

1. **Core:** tập hợp Functions, Categories và Subcategories để diễn đạt kết quả mong muốn về quản lý rủi ro quyền riêng tư.
2. **Profiles:** cách chọn và ưu tiên các kết quả trong Core theo bối cảnh, mục tiêu và mức rủi ro của tổ chức.
3. **Implementation Tiers:** mô tả mức độ chặt chẽ và nhất quán của cách tổ chức quản lý rủi ro quyền riêng tư.

~~~mermaid
flowchart TD
    A["NIST Privacy Framework"] --> B["Core"]
    A --> C["Profiles"]
    A --> D["Implementation Tiers"]
    B --> E["Functions"]
    E --> F["Categories"]
    F --> G["Subcategories"]
    C --> H["Current Profile"]
    C --> I["Target Profile"]
    H --> J["Khoảng trống và ưu tiên"]
    I --> J
    D --> K["Mức độ thực hành quản trị"]
    J --> L["Roadmap và hành động"]
    K --> L
~~~

**Không nên hiểu ba thành phần là ba bước tuần tự cố định.** Core cung cấp ngôn ngữ mô tả kết quả; Profile giúp chọn điều cần đạt; Tiers giúp trao đổi về cách quản lý rủi ro. Tổ chức có thể điều chỉnh chúng theo quy mô và bối cảnh, miễn là giải thích được phạm vi, lựa chọn và lý do.

## 4. Năm Function của Privacy Framework 1.0

Core 1.0 có năm Function, thường được ký hiệu bằng hậu tố **-P** để phân biệt với các Function tương ứng trong Cybersecurity Framework:

| Function | Mục tiêu | Câu hỏi điều hành |
| --- | --- | --- |
| **Identify-P (ID-P)** | Hiểu cách dữ liệu được xử lý và các rủi ro quyền riêng tư liên quan | Dữ liệu nào, của ai, đi đâu, được dùng để làm gì và tạo tác động gì? |
| **Govern-P (GV-P)** | Thiết lập chính sách, vai trò, trách nhiệm và chiến lược quản lý rủi ro | Ai quyết định, giám sát và chịu trách nhiệm về privacy? |
| **Control-P (CT-P)** | Quản lý cách dữ liệu được xử lý phù hợp với kỳ vọng và lựa chọn của cá nhân | Thu thập, sử dụng và chia sẻ dữ liệu có được kiểm soát đúng mục đích không? |
| **Communicate-P (CM-P)** | Truyền đạt thông tin và hỗ trợ nhận thức về hoạt động xử lý | Cá nhân và các bên liên quan có được thông tin dễ hiểu, đúng lúc không? |
| **Protect-P (PR-P)** | Bảo vệ dữ liệu khỏi truy cập, sử dụng, tiết lộ, sửa đổi hoặc mất mát không phù hợp | Các biện pháp bảo vệ dữ liệu và hệ thống có hiệu lực không? |

Các Function hỗ trợ nhau. Ví dụ, muốn bảo vệ dữ liệu vị trí (Protect-P), tổ chức cần biết vị trí được thu ở đâu (Identify-P), có chính sách ai được dùng và vì sao (Govern-P), có cơ chế giới hạn việc sử dụng (Control-P), và giải thích lựa chọn cho người dùng (Communicate-P).

### 4.1. Identify-P — hiểu dữ liệu và rủi ro

Identify-P tập trung xây dựng hiểu biết về hoạt động xử lý, hệ sinh thái, bối cảnh và các rủi ro quyền riêng tư. Những việc thường gặp:

- Lập inventory dữ liệu, hệ thống, luồng xử lý, mục đích và bên nhận.
- Hiểu nhóm cá nhân, nhu cầu, kỳ vọng và bối cảnh sử dụng dịch vụ.
- Nhận diện tác động có thể xảy ra khi dữ liệu được thu, kết hợp, suy luận, chia sẻ hoặc giữ.
- Đánh giá rủi ro, mức độ ưu tiên và cách quản lý rủi ro trong chiến lược tổ chức.

**Ví dụ:** trước khi thêm SDK bản đồ, nhóm sản phẩm lập sơ đồ vị trí từ ứng dụng tới backend và nhà cung cấp; xác định vị trí chính xác có cần thiết không, người dùng nào bị ảnh hưởng và SDK có tự thu metadata nào khác.

### 4.2. Govern-P — thiết lập trách nhiệm và cách ra quyết định

Govern-P đưa privacy vào governance và quản trị rủi ro ở cấp tổ chức:

- Xây dựng chính sách, quy trình, tiêu chuẩn và cơ chế phê duyệt.
- Phân định vai trò và thẩm quyền giữa Product, Engineering, Privacy, Security, Legal, Data và vendor owner.
- Giám sát việc thực hiện và xử lý ngoại lệ.
- Kết nối rủi ro quyền riêng tư với chiến lược, nguồn lực và khẩu vị rủi ro của tổ chức.

**Ví dụ:** mọi tính năng dùng dữ liệu sức khỏe cần có owner, lý do xử lý, đánh giá tác động khi thuộc trường hợp cần thiết, danh sách bên nhận và người phê duyệt. Việc thay đổi mục đích phải kích hoạt review lại.

### 4.3. Control-P — quản lý hoạt động xử lý

Control-P tập trung vào cách dữ liệu được thu thập, sử dụng, lưu, liên kết, chia sẻ và quản lý theo lựa chọn hoặc kỳ vọng của cá nhân:

- Xác định chính sách xử lý cho từng mục đích và loại dữ liệu.
- Giới hạn hoặc điều chỉnh việc thu thập, sử dụng và chia sẻ.
- Thực thi lựa chọn, thay đổi, giới hạn và yêu cầu liên quan của cá nhân khi áp dụng.
- Quản lý dữ liệu trong toàn bộ vòng đời.

**Ví dụ:** một ứng dụng chỉ thu vị trí một lần khi người dùng bấm “Tìm cửa hàng gần tôi”, không tiếp tục theo dõi nền và có phương án nhập địa chỉ thủ công.

### 4.4. Communicate-P — truyền đạt minh bạch

Communicate-P giúp cá nhân và các bên liên quan hiểu hoạt động xử lý và cách quản lý privacy:

- Cung cấp thông tin về mục đích và cách dữ liệu được xử lý.
- Thông báo về các lựa chọn và ảnh hưởng của lựa chọn.
- Truyền đạt chính sách, thay đổi và trách nhiệm tới nhân viên/đối tác.
- Thiết kế nội dung, thời điểm và kênh thông tin phù hợp người nhận.

**Ví dụ:** trước khi bật analytics marketing, giao diện giải thích dữ liệu nào được dùng và cho mục đích nào; từ chối analytics marketing không vô tình tắt chức năng thiết yếu.

### 4.5. Protect-P — bảo vệ dữ liệu và hệ thống

Protect-P tập trung vào biện pháp bảo vệ dữ liệu và hệ thống xử lý:

- Bảo vệ định danh, xác thực và quyền truy cập.
- Bảo vệ tính bí mật, toàn vẹn và khả năng sẵn sàng của dữ liệu.
- Giảm nguy cơ truy cập, sử dụng, tiết lộ hoặc thay đổi trái phép.
- Tích hợp bảo mật vào lưu trữ, truyền, backup, logging và vận hành.

**Ví dụ:** mã hóa dữ liệu khi truyền/lưu, phân quyền theo tenant, không ghi token vào log và kiểm tra quyền ở API cấp bản ghi.

**Protect-P không thay thế bốn Function còn lại.** Nếu một tổ chức bảo vệ hoàn hảo một cơ sở dữ liệu nhưng thu dữ liệu không cần thiết, không thông báo mục đích và chia sẻ rộng cho vendor thì chương trình privacy vẫn chưa đầy đủ.

## 5. Categories và Subcategories: biến nguyên tắc thành kết quả có thể kiểm tra

Mỗi Function được chia thành Categories, rồi tới Subcategories mô tả kết quả cụ thể. Tổ chức dùng chúng để diễn đạt điều muốn đạt và xây dựng phép kiểm tra phù hợp.

Ví dụ các nhóm trong Privacy Framework 1.0:

| Function | Một số Category trong Core 1.0 | Ví dụ đầu ra cần đạt |
| --- | --- | --- |
| Identify-P | Inventory and Mapping; Business Environment; Data Processing Ecosystem; Risk Assessment; Risk Management Strategy | Có bản đồ dữ liệu và luồng chia sẻ; hiểu bối cảnh, nhóm cá nhân và rủi ro |
| Govern-P | Governance Policies, Processes, and Procedures; Oversight; Cybersecurity and Privacy Risk Management | Có chính sách, owner, giám sát và cơ chế xử lý rủi ro |
| Control-P | Data Processing Policies, Processes, and Procedures; Data Management; Disassociated Processing | Quản lý mục đích, lựa chọn, quyền và kỹ thuật giảm khả năng liên kết khi phù hợp |
| Communicate-P | Communication Policies, Processes, and Procedures; Data Processing Awareness | Thông tin và lựa chọn được truyền đạt phù hợp, nhân viên hiểu trách nhiệm |
| Protect-P | Data Processing Policies, Processes, and Procedures; Identity Management, Authentication, and Access Control; Data Security | Có quyền tối thiểu, bảo vệ dữ liệu, tính toàn vẹn và kiểm soát lưu trữ/truyền |

Tên Category ở bảng trên là bản tóm tắt để học. Khi xây dựng crosswalk hoặc đánh giá chính thức, cần tham chiếu **đúng tên, mã và nội dung Subcategory trong Core Version 1.0**; không dùng bảng tóm tắt này thay tài liệu gốc.

### 5.1. Ví dụ đọc một Subcategory

Giả sử tổ chức cần đạt kết quả: “dữ liệu cá nhân được xử lý theo mục đích đã xác định và các trường không cần thiết được giảm bớt”.

Có thể chuyển thành chuỗi kiểm soát:

1. **Kết quả mong muốn:** chỉ xử lý dữ liệu cần thiết cho mục đích đã xác định.
2. **Quy trình:** mỗi API/event có schema allowlist, mục đích, owner và thời hạn.
3. **Kiểm soát kỹ thuật:** loại bỏ trường không cần, hạn chế quyền, tách dữ liệu theo mục đích.
4. **Bằng chứng:** data inventory, schema, cấu hình SDK, request canary và kết quả rà soát.
5. **Đo hiệu lực:** test không phát trường ngoài allowlist ở client, server, log và vendor.

Không nên coi việc có policy hoặc điền một ô checklist là hoàn thành Subcategory. Cần xác định **kết quả cần đạt và bằng chứng cho thấy nó có hiệu lực** trong môi trường thực tế.

## 6. Profiles: Current Profile và Target Profile

Profile mô tả những kết quả trong Core có liên quan tới tổ chức, sản phẩm hoặc hoạt động xử lý được đánh giá. Nó giúp biến Framework từ danh sách tham khảo thành **bức tranh hiện trạng và mục tiêu có ưu tiên**.

### 6.1. Current Profile

Current Profile mô tả trạng thái hiện tại dựa trên bằng chứng:

- Quy trình và kiểm soát đang tồn tại.
- Mức độ thực thi và phạm vi bao phủ.
- Những kết quả đã đạt, chưa đạt hoặc chưa có bằng chứng.
- Rủi ro, ngoại lệ và giới hạn hiện hành.

Current Profile không nên được xây dựng chỉ từ phỏng vấn hoặc câu trả lời “đã làm”. Cần kiểm tra chính sách, cấu hình, giao dịch mẫu, log, request, kết quả xử lý quyền và bằng chứng bên nhận.

### 6.2. Target Profile

Target Profile mô tả trạng thái mong muốn phù hợp mục tiêu, rủi ro, nguồn lực và yêu cầu áp dụng. Nó không nhất thiết là toàn bộ mọi Subcategory với cùng mức ưu tiên. Ví dụ:

- Hệ thống mobile có vị trí chính xác cần kiểm soát đặc biệt ở mục đích, lựa chọn, chạy nền và chia sẻ.
- Nền tảng học tập cần ưu tiên dữ liệu trẻ em, người giám hộ, hồ sơ học tập và quyền xóa.
- Nền tảng analytics cần ưu tiên danh mục event, vendor, ID bút danh, retention và quyền từ chối.

### 6.3. Khoảng trống giữa hiện tại và mục tiêu

| Kết quả | Current Profile | Target Profile | Khoảng trống/hành động |
| --- | --- | --- | --- |
| Inventory luồng analytics | Có danh sách SDK nhưng thiếu event và trường tự thu | Có mapping event/field/vendor/region/mục đích | Kiểm tra runtime request và cập nhật inventory |
| Lựa chọn người dùng | Banner hiển thị nhưng server-side event chưa kiểm soát | Mọi điểm gửi tuân thủ trạng thái/lựa chọn phù hợp | Đồng bộ trạng thái client/backend/queue và test từ chối |
| Retention | DB chính có TTL, log/vendor chưa có kiểm tra | Tất cả kho và bên nhận có lịch lưu/xóa rõ | Bổ sung retention register, job và xác minh bên nhận |
| Quyền truy cập | Role chung cho đội hỗ trợ | Phân quyền theo nhiệm vụ, tenant và hồ sơ | Tách role, audit trail và test truy cập chéo |

**Khoảng trống phải dẫn đến hành động có owner, thời hạn và bằng chứng.** Một Target Profile không có nguồn lực hoặc quyết định triển khai chỉ là mong muốn.

## 7. Implementation Tiers

Privacy Framework 1.0 mô tả bốn Tier, từ cách quản lý rủi ro ít chính thức tới cách thích ứng và cải tiến liên tục:

| Tier | Mô tả tổng quát | Dấu hiệu thực hành |
| --- | --- | --- |
| **Tier 1 — Partial** | Cách quản lý rủi ro còn thiếu tính chính thức hoặc phản ứng theo từng trường hợp | Có một số hoạt động, nhưng chưa nhất quán, phụ thuộc cá nhân và ít phối hợp |
| **Tier 2 — Risk Informed** | Nhận thức về rủi ro đã có và một số hoạt động được định hướng theo rủi ro | Có phê duyệt và ưu tiên ở một số nhóm, nhưng chưa tích hợp đồng bộ toàn tổ chức |
| **Tier 3 — Repeatable** | Quy trình được xác định, phê duyệt và thực hiện nhất quán hơn | Có chính sách, owner, bằng chứng định kỳ, cơ chế liên chức năng và kiểm soát thay đổi |
| **Tier 4 — Adaptive** | Thực hành được cải tiến dựa trên đo lường, học hỏi và thay đổi bối cảnh | Rủi ro được giám sát liên tục, phản hồi nhanh, tích hợp vào quyết định và cải tiến chủ động |

Tiers **không phải thang chứng nhận và không mặc định Tier 4 là mục tiêu bắt buộc cho mọi tổ chức**. Mức phù hợp phụ thuộc quy mô, bối cảnh, nguồn lực, độ nhạy dữ liệu và hậu quả đối với cá nhân. Điều quan trọng là mức thực hành tương xứng với rủi ro, không chỉ đạt một nhãn cao hơn.

### 7.1. Ví dụ áp dụng Tiers cho yêu cầu xóa

- **Tier 1:** xử lý yêu cầu xóa thủ công khi có người nhắc; phụ thuộc nhân viên biết phải tìm ở đâu.
- **Tier 2:** nhận thức được database và analytics có dữ liệu; một số nhóm có checklist, nhưng kết quả vendor chưa được theo dõi nhất quán.
- **Tier 3:** có workflow, owner, thời hạn, inventory kho dữ liệu, kiểm soát bên nhận, audit trail và kiểm tra mẫu định kỳ.
- **Tier 4:** theo dõi lỗi xóa, phát hiện drift, đo kết quả end-to-end, phân tích nguyên nhân và cập nhật thiết kế khi hệ thống/nhà cung cấp thay đổi.

Một tổ chức không nên tuyên bố Tier 3 chỉ vì đã ban hành quy trình. Cần bằng chứng cho thấy các nhóm thực sự làm theo và các ngoại lệ được xử lý có kiểm soát.

## 8. Kết hợp với quản trị rủi ro doanh nghiệp và cybersecurity

Privacy Framework được xây dựng để có thể phối hợp với hệ thống quản trị rủi ro và cybersecurity. Nó giúp đưa thảo luận về quyền riêng tư vào cùng ngôn ngữ quản trị với lãnh đạo, quản lý sản phẩm và kỹ thuật.

| Thành phần | Câu hỏi | Cách kết hợp |
| --- | --- | --- |
| Enterprise Risk Management (ERM) | Rủi ro quyền riêng tư nào cần được ưu tiên ở cấp tổ chức? | Liên kết kịch bản tác động cá nhân với risk register, owner và quyết định đầu tư |
| NIST Cybersecurity Framework | Hệ thống và dữ liệu được bảo vệ về kỹ thuật ra sao? | Dùng các biện pháp bảo mật hỗ trợ Protect-P và giảm một phần privacy risk |
| Data governance | Ai sở hữu dữ liệu, chất lượng, quyền sử dụng và retention? | Liên kết inventory, lineage, classification, access và lifecycle |
| DPIA/PIA | Hoạt động xử lý có thể tác động đến cá nhân như thế nào? | Dùng Privacy Framework để cấu trúc quản trị; dùng DPIA/PIA để phân tích hoạt động cụ thể theo yêu cầu áp dụng |
| Compliance/legal register | Nghĩa vụ pháp lý/hợp đồng nào có liên quan? | Map yêu cầu thành kiểm soát và bằng chứng trong Profile |
| Product lifecycle | Khi nào đánh giá quyền riêng tư? | Đưa review vào thiết kế, phát triển, release, vendor onboarding và thay đổi mục đích |

### 8.1. Framework không thay thế luật

Một tổ chức có thể dùng PF để quản lý rủi ro tốt hơn, nhưng vẫn phải xác định luật và nghĩa vụ áp dụng theo nơi có chủ thể dữ liệu, nơi xử lý, loại dữ liệu, vai trò các bên và lĩnh vực. Các nghĩa vụ về cơ sở xử lý, đồng ý, thông báo, chuyển dữ liệu, quyền xóa, thời hạn báo cáo sự cố hoặc DPIA không tự được xác định chỉ bằng việc chọn Subcategory.

Khi có khác biệt giữa baseline nội bộ và yêu cầu pháp luật, cần xử lý theo **nghĩa vụ pháp lý áp dụng**, đồng thời ghi nhận cách ánh xạ vào Profile. Không dùng một kết quả “đã triển khai NIST PF” làm lý do miễn trừ tuân thủ.

## 9. Áp dụng Privacy Framework trong một dự án

Một cách áp dụng thực tế có thể chia thành các bước sau. Tổ chức có thể điều chỉnh thứ tự hoặc lặp lại khi bối cảnh thay đổi.

### Bước 1 — Xác định bối cảnh

Chọn phạm vi: toàn tổ chức, một sản phẩm, một hệ thống, một quy trình hoặc một hoạt động xử lý. Xác định mục tiêu, nhóm cá nhân, loại dữ liệu, bên nhận, thị trường và yêu cầu liên quan.

### Bước 2 — Lập inventory và mapping

Liệt kê dữ liệu thu, mục đích, nguồn, luồng truyền, hệ thống lưu, SDK/vendor, quyền truy cập, retention, backup và quy trình thực hiện quyền. Bao gồm cả log, cache, export, model/analytics và dữ liệu dẫn xuất khi có.

### Bước 3 — Nhận diện tác động và rủi ro

Mô tả hậu quả đối với cá nhân, ví dụ mất quyền kiểm soát, giám sát, kỳ thị, gian lận, mất cơ hội hoặc rủi ro an toàn. Đánh giá mức nghiêm trọng, khả năng, nhóm dễ bị ảnh hưởng và điểm chưa chắc chắn.

### Bước 4 — Xây dựng Current Profile

Chọn Categories/Subcategories liên quan và đánh giá trạng thái dựa trên bằng chứng. Ghi rõ phần đã triển khai, chưa có, chưa hiệu quả hoặc không áp dụng cùng lý do.

### Bước 5 — Thiết lập Target Profile

Xác định kết quả cần đạt để đáp ứng mục tiêu và mức rủi ro chấp nhận được. Ưu tiên theo hậu quả với cá nhân, nghĩa vụ và phụ thuộc giữa các kiểm soát.

### Bước 6 — Lập roadmap

Mỗi khoảng trống có owner, nguồn lực, thời hạn, biện pháp tạm thời, chỉ số và phép kiểm thử nghiệm thu. Không dàn trải mọi Subcategory theo mức ưu tiên như nhau.

### Bước 7 — Triển khai và kiểm chứng

Kiểm tra cấu hình, API, SDK, quyền, thông báo, chia sẻ, retention, xóa và hành vi hệ thống. Thực hiện cả positive test, negative test và kịch bản thay đổi/khôi phục.

### Bước 8 — Theo dõi và cập nhật

Đánh giá lại khi thêm dữ liệu/mục đích, vendor, thị trường, mô hình AI, môi trường lưu trữ, thay đổi pháp luật hoặc xảy ra sự cố. Cập nhật Current/Target Profile và quyết định rủi ro còn lại.

~~~mermaid
flowchart TD
    A["Chọn phạm vi và bối cảnh"] --> B["Inventory và mapping dữ liệu"]
    B --> C["Nhận diện tác động và rủi ro"]
    C --> D["Current Profile"]
    D --> E["Target Profile"]
    E --> F["Khoảng trống, owner và roadmap"]
    F --> G["Triển khai kiểm soát"]
    G --> H["Test và thu bằng chứng"]
    H --> I["Theo dõi và cập nhật"]
    I -->|"Thay đổi/sự cố"| B
~~~

## 10. Tình huống thực hành: ứng dụng tìm điểm nhận hàng

Một công ty triển khai ứng dụng giúp khách hàng tìm điểm nhận hàng gần nhất. Nhóm phát triển dự định:

- Thu vị trí chính xác khi app được mở và tiếp tục gửi vị trí mỗi vài phút.
- Dùng SDK analytics để đo hành trình sử dụng.
- Chia sẻ event với nhà cung cấp bản đồ và nhà cung cấp analytics.
- Lưu lịch sử vị trí 12 tháng để “cải thiện mô hình gợi ý”.
- Cho phép nhân viên hỗ trợ tìm lịch sử theo mã khách hàng.

### 10.1. Identify-P: hiểu hoạt động xử lý

Lập bản đồ vị trí từ thiết bị tới backend và hai nhà cung cấp. Xác định vị trí chính xác, ID thiết bị, timestamp, lịch sử tìm kiếm và các event được gửi tự động. Phân biệt thao tác tìm điểm gần đây với hoạt động theo dõi hành trình.

### 10.2. Govern-P: ai quyết định và chịu trách nhiệm?

Xác định owner sản phẩm, Privacy, Security, Legal, Data và vendor owner. Quy định mục đích nào được phép, ai phê duyệt SDK và trường dữ liệu, thời hạn, quyền nhân viên hỗ trợ và điều kiện review lại.

### 10.3. Control-P: giảm và kiểm soát việc xử lý

Xem có thể dùng vị trí gần đúng, vị trí một lần hoặc nhập địa chỉ thủ công không. Chỉ gửi event cần thiết, tách mục đích analytics và bản đồ, kiểm tra lựa chọn áp dụng, tắt theo dõi nền nếu không cần, giảm thời hạn lịch sử và có workflow xử lý quyền dữ liệu.

### 10.4. Communicate-P: giải thích và lựa chọn

Thông báo rõ khi nào vị trí được truy cập, cho mục đích nào, có gửi sang bên nào và lựa chọn ra sao. Tránh dùng một mô tả chung “cải thiện trải nghiệm” cho cả định vị chức năng và phân tích hành vi.

### 10.5. Protect-P: bảo vệ dữ liệu

Dùng TLS, quyền truy cập theo tenant/role, quản lý khóa, giới hạn tìm kiếm theo khách hàng, log không chứa tọa độ bản rõ và kiểm soát export. Kiểm tra các request thực tế từ ứng dụng và SDK.

### 10.6. Current Profile và Target Profile rút gọn

| Hạng mục | Hiện trạng giả định | Mục tiêu | Bằng chứng nghiệm thu |
| --- | --- | --- | --- |
| Vị trí | Thu chính xác mỗi vài phút | Thu một lần hoặc gần đúng khi người dùng yêu cầu | Test quyền OS, network và trạng thái chạy nền |
| Analytics | Gửi ID ổn định và URL đầy đủ | Chỉ gửi event/field cần thiết theo mục đích | Canary test ở client, gateway và vendor |
| Retention | Giữ 12 tháng mặc định | Thời hạn theo nhu cầu đã chứng minh | TTL, deletion job và kiểm tra dữ liệu hết hạn |
| Hỗ trợ | Nhân viên có thể tra lịch sử rộng | Quyền theo nhiệm vụ, tenant và thời gian cần | Test role, log truy cập và export |
| Minh bạch | Một thông báo chung | Thông báo theo từng mục đích và lựa chọn phù hợp | UX review và test từ chối/rút lại |

**Kết quả mong muốn:** công ty vẫn giúp khách tìm điểm nhận hàng, nhưng giảm dữ liệu vị trí, giới hạn chia sẻ và lưu giữ, đồng thời có bằng chứng các biện pháp hoạt động. Việc triển khai cần tiếp tục đánh giá nghĩa vụ pháp lý và tác động quyền riêng tư theo bối cảnh thực tế.

## 11. Ánh xạ Framework với vòng đời dữ liệu cá nhân

Năm Function có thể cùng tham gia ở nhiều giai đoạn; không nên hiểu mỗi Function chỉ áp dụng một lần.

| Giai đoạn dữ liệu | Identify-P | Govern-P | Control-P | Communicate-P | Protect-P |
| --- | --- | --- | --- | --- | --- |
| **Xác định mục đích** | Hiểu bối cảnh và nhóm cá nhân | Phê duyệt mục đích và owner | Giới hạn phạm vi xử lý | Giải thích mục đích dự kiến | Bảo vệ tài liệu và hệ thống phân tích |
| **Thu thập** | Inventory nguồn và trường | Quy định quyền, trách nhiệm | Minimization, lựa chọn, validation | Thông báo và lựa chọn | Bảo vệ API, form, thiết bị |
| **Sử dụng/phân tích** | Nhận diện suy luận và rủi ro | Giám sát việc dùng đúng mục đích | Kiểm soát feature, access và reuse | Truyền đạt thay đổi liên quan | Bảo vệ dữ liệu và model |
| **Chia sẻ** | Mapping bên nhận và dữ liệu | Quản trị hợp đồng/đối tác | Giới hạn event, payload và quyền | Thông tin phù hợp về bên nhận | TLS, key, IAM, logging |
| **Lưu giữ** | Biết kho và bản sao | Ban hành retention policy | TTL, hạn chế sử dụng và ngoại lệ | Giải thích thời hạn/tiêu chí | Mã hóa, backup, truy cập |
| **Thực hiện quyền** | Truy xuất dữ liệu liên quan | Quy định owner và xử lý ngoại lệ | Access, sửa, xóa, hạn chế theo luật áp dụng | Hướng dẫn và cập nhật trạng thái | Xác minh, bảo vệ kênh và chứng cứ |
| **Kết thúc/xóa** | Theo dõi bản dẫn xuất/bên nhận | Giám sát workflow và trách nhiệm | Deletion, suppression, xử lý bản sao | Truyền đạt kết quả phù hợp | Bảo vệ dữ liệu còn phải giữ hợp lệ |

Ví dụ cho quyền xóa: Identify-P giúp biết dữ liệu nằm trong DB, log, archive và vendor; Govern-P xác định ai quyết định và xử lý ngoại lệ; Control-P vận hành workflow xóa; Communicate-P hướng dẫn người dùng và cập nhật kết quả; Protect-P bảo vệ danh tính, yêu cầu và bằng chứng trong quá trình xử lý.

## 12. Đo hiệu quả và quản lý khoảng trống

Framework không bắt buộc một bộ KPI chung cho mọi tổ chức. Chỉ số nên đo kết quả thực chất và gắn với rủi ro, ví dụ:

| Chỉ số gợi ý | Điều cần phản ánh | Lưu ý |
| --- | --- | --- |
| Tỷ lệ luồng dữ liệu có owner/mục đích được xác định | Mức hiểu biết về hoạt động xử lý | Cần kiểm tra mapping có đúng với runtime không |
| Tỷ lệ event/API tuân thủ schema allowlist | Hiệu quả minimization | Kiểm tra cả metadata tự sinh bởi SDK/proxy |
| Tỷ lệ yêu cầu quyền xử lý thành công end-to-end | Khả năng thực thi quyền | Đo cả vendor, backup/ngoại lệ và thời gian hợp lệ |
| Số phát hiện chia sẻ ngoài mục đích | Mức kiểm soát vendor và egress | Phân loại theo mức tác động và nguyên nhân |
| Tỷ lệ kiểm soát được test lại sau thay đổi | Độ bền của baseline | Không chỉ đếm số lần chạy pipeline |
| Tỷ lệ CAPA được xác minh hiệu quả | Chất lượng khắc phục | Chỉ tính đóng khi có evidence |
| Số thay đổi kích hoạt review privacy đúng lúc | Tích hợp framework vào vòng đời sản phẩm | Kiểm tra review diễn ra trước khi dữ liệu mới được xử lý |

Không nên dùng “số lượng Subcategory đã đánh dấu hoàn thành” làm thước đo duy nhất. Có thể hoàn thành nhiều checklist nhưng vẫn bỏ sót tác động nghiêm trọng nếu phạm vi, nhóm người hoặc luồng dữ liệu chưa được xác định đúng.

## 13. Version 1.1 IPD: điểm cần theo dõi khi Framework cập nhật

NIST công bố dự án Version 1.1 nhằm cập nhật Privacy Framework để **căn chỉnh với Cybersecurity Framework 2.0**, đáp ứng nhu cầu quản trị rủi ro hiện tại và tăng khả năng sử dụng. Bản Initial Public Draft năm 2025 có tài liệu mapping từ Core 1.0 sang Core 1.1 IPD để người dùng theo dõi thay đổi Category/Subcategory.

Vì bản 1.1 IPD là dự thảo, không nên thay thế nguyên trạng Core 1.0 trong một báo cáo chính thức mà không ghi rõ phiên bản. Nếu tổ chức thử áp dụng nội dung dự thảo, hãy:

1. Ghi rõ **1.1 IPD**, ngày/tài liệu tham chiếu và trạng thái dự thảo.
2. Không gọi nội dung IPD là yêu cầu cuối cùng hoặc nghĩa vụ pháp lý.
3. Duy trì mapping giữa Profile hiện tại và các Category/Subcategory trong 1.0 để không mất khả năng truy vết.
4. Xác định phần thử nghiệm, giả định và quyết định nội bộ dựa trên draft.
5. Kiểm tra trang NIST trước khi cập nhật tài liệu, hợp đồng, audit criteria hoặc roadmap chính thức.

Đường dẫn tham khảo:

- Trang dự án Version 1.1: https://www.nist.gov/privacy-framework/new-projects/privacy-framework-version-11
- NIST CSWP 40 — Privacy Framework 1.1 Initial Public Draft: https://csrc.nist.gov/pubs/cswp/40/nist-privacy-framework-11/ipd

## 14. Những hiểu lầm thường gặp

| Nhận định sai | Vì sao chưa đúng | Cách hiểu phù hợp |
| --- | --- | --- |
| “NIST Privacy Framework là luật” | Framework là công cụ tự nguyện và không có hiệu lực pháp luật riêng | Dùng để quản lý rủi ro; xác định nghĩa vụ theo luật áp dụng |
| “Có NIST PF là được chứng nhận” | Framework không phải chương trình chứng nhận thống nhất | Báo cáo mức áp dụng phải nêu phạm vi, tiêu chí và bằng chứng |
| “Privacy chỉ là bảo mật dữ liệu” | Tác động có thể đến từ thu thập, suy luận, profiling hoặc sử dụng sai mục đích | Xem cả hoạt động xử lý và hậu quả với cá nhân |
| “Protect-P là Function quan trọng nhất” | Bảo vệ kỹ thuật không thay cho nhận diện, governance, control và communication | Cân bằng năm Function theo rủi ro |
| “Current Profile hoàn thành nghĩa là đã đạt Target Profile” | Hai Profile mô tả trạng thái khác nhau | So khoảng trống, xác định hành động và kiểm chứng |
| “Tier 4 luôn tốt hơn và bắt buộc” | Tier phản ánh cách quản lý, không phải chứng chỉ hay đích chung | Chọn mức phù hợp với bối cảnh và hậu quả |
| “Có policy là đủ để chứng minh Subcategory” | Policy không chứng minh hiệu lực vận hành | Dùng cấu hình, giao dịch mẫu, log, test và evidence |
| “Mọi Subcategory đều áp dụng cho mọi sản phẩm” | Mức liên quan phụ thuộc bối cảnh và phạm vi | Ghi lý do áp dụng/không áp dụng và rủi ro còn lại |
| “1.1 IPD đã là bản cuối” | IPD là dự thảo; trang NIST ghi bản cuối đang chờ | Ghi đúng trạng thái và kiểm tra nguồn chính thức |
| “Framework thay thế DPIA/PIA” | Framework hỗ trợ quản trị; DPIA/PIA đánh giá hoạt động cụ thể theo bối cảnh/nghĩa vụ | Kết hợp công cụ đúng mục đích |

## 15. Checklist bắt đầu áp dụng NIST Privacy Framework

### Xác định phạm vi và quản trị

- [ ] Xác định tổ chức/sản phẩm/hoạt động xử lý nằm trong phạm vi.
- [ ] Ghi rõ phiên bản framework và nguồn tài liệu chính thức được sử dụng.
- [ ] Có sponsor, owner, nhóm liên chức năng và cơ chế ra quyết định.
- [ ] Xác định luật, hợp đồng, chính sách và các tiêu chí bổ sung cần áp dụng.

### Hiểu dữ liệu và rủi ro

- [ ] Có inventory và data flow mapping cho nguồn, mục đích, người nhận, nơi lưu và bản sao.
- [ ] Xác định nhóm cá nhân, nhu cầu, kỳ vọng và nhóm dễ chịu tác động.
- [ ] Đánh giá hậu quả của hoạt động xử lý, không chỉ nguy cơ mất an ninh.
- [ ] Xem xét bên thứ ba, SDK, AI/analytics, log, backup, retention và quyền dữ liệu.

### Profile và triển khai

- [ ] Tạo Current Profile dựa trên bằng chứng.
- [ ] Xây Target Profile có ưu tiên và căn cứ rõ.
- [ ] So khoảng trống và lập roadmap gồm owner, hạn, nguồn lực và test.
- [ ] Chọn Tiers phù hợp với bối cảnh; không dùng Tier như nhãn chứng nhận.
- [ ] Đưa các kết quả cần đạt vào thiết kế, hợp đồng, quy trình, cấu hình và kiểm thử.

### Theo dõi và cải tiến

- [ ] Đo hiệu quả bằng chỉ số phản ánh kết quả với cá nhân.
- [ ] Re-assess khi thay đổi mục đích, dữ liệu, SDK/vendor, region, mô hình hoặc quy định.
- [ ] Kiểm chứng control ở runtime và các bên nhận, không chỉ đọc policy.
- [ ] Theo dõi CAPA và cập nhật Profile sau khi biện pháp có bằng chứng hoạt động.
- [ ] Ghi rõ rủi ro còn lại, giới hạn và quyết định có thẩm quyền.

## 16. Ghi nhớ

**NIST Privacy Framework là công cụ quản lý rủi ro quyền riêng tư theo cách tiếp cận cấp tổ chức.** Version 1.0 tổ chức nội dung thành năm Function: Identify-P, Govern-P, Control-P, Communicate-P và Protect-P; Core cung cấp Categories/Subcategories, Profiles thể hiện hiện trạng và mục tiêu, còn Implementation Tiers mô tả cách tổ chức quản lý rủi ro.

Áp dụng hiệu quả đòi hỏi đi từ **hoạt động xử lý và tác động đến cá nhân**, thiết lập trách nhiệm, giới hạn dữ liệu, truyền đạt minh bạch, bảo vệ hệ thống và kiểm chứng bằng bằng chứng. Framework hỗ trợ Privacy by Design và quản trị rủi ro trong toàn bộ vòng đời dữ liệu; nó không thay thế pháp luật, DPIA/PIA hay trách nhiệm của tổ chức đối với người có dữ liệu đang được xử lý.
