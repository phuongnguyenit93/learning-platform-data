# Privacy by Design là gì

**Chương:** Privacy by Design  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — tìm hiểu cách bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch đến quyền của chủ thể dữ liệu; thực hành thiết kế, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

Hãy tưởng tượng một nền tảng học tập ra mắt tính năng nhắc học. Đội sản phẩm muốn biết ai đang chậm tiến độ, kỹ sư đề xuất ghi toàn bộ sự kiện nhấp chuột, nhóm dữ liệu muốn giữ lịch sử vô thời hạn để phát triển mô hình AI, còn nhà cung cấp gửi email đề nghị nhận cả hồ sơ học viên. Tới sát ngày phát hành, tổ chức mới hỏi: “Có cần thêm một mục trong chính sách quyền riêng tư không?” Dù bổ sung thông báo và mã hóa dữ liệu, nhiều lựa chọn thiết kế đã tạo ra **nhu cầu thu thập quá mức, khó giới hạn quyền truy cập và khó xóa dữ liệu khi mục đích kết thúc**.

**Privacy by Design (PbD)** là cách **đưa yêu cầu bảo vệ quyền riêng tư vào mục tiêu, kiến trúc, luồng nghiệp vụ, giao diện, dữ liệu, mặc định hệ thống và kiểm soát vận hành ngay từ giai đoạn thiết kế**, rồi duy trì trong toàn bộ vòng đời sản phẩm. Thay vì xem quyền riêng tư là vấn đề được xử lý sau một sự cố hoặc sau khi tính năng đã hoạt động, PbD biến nó thành **điều kiện chất lượng có thể kiểm tra** của sản phẩm và dịch vụ.

Điểm cốt lõi không phải “không được xử lý dữ liệu cá nhân”. Một hệ thống vẫn có thể cần dữ liệu để cung cấp dịch vụ, bảo vệ tài khoản, thực hiện nghĩa vụ hợp lệ hoặc hỗ trợ người dùng. PbD yêu cầu đội ngũ **xác định mục đích, kiểm chứng tính cần thiết, hạn chế phạm vi và tác động, lựa chọn phương án ít xâm phạm hơn khi có thể**, rồi chứng minh các kiểm soát thực sự vận hành.

> **Lưu ý về pháp luật và tiêu chuẩn:** Bài phân tích PbD như một phương pháp thiết kế và quản trị. Trong GDPR, khái niệm **data protection by design and by default** được quy định tại Điều 25 với các điều kiện và yếu tố đánh giá riêng. Không tự suy ra mọi tổ chức và quốc gia đều chịu cùng điều khoản, công thức hoặc yêu cầu kỹ thuật. Một phương án kỹ thuật “có vẻ riêng tư” không thay thế việc đánh giá căn cứ xử lý, thông báo, quyền của cá nhân và nghĩa vụ theo quy định áp dụng. Đây là tài liệu học tập, không phải ý kiến tư vấn pháp lý.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **Privacy by Design** và vì sao phải bắt đầu từ xác định mục đích, kiến trúc dữ liệu và trải nghiệm người dùng.
2. Trình bày **bảy nguyên tắc nền tảng** thường gắn với khung Privacy by Design của Ann Cavoukian và vận dụng chúng ở cấp sản phẩm.
3. Phân biệt **PbD**, **Privacy by Default**, **Security by Design**, **Data Protection by Design**, **privacy notice** và **tuân thủ pháp luật**.
4. Chuyển yêu cầu quyền riêng tư thành **acceptance criteria**, cấu hình, hợp đồng dữ liệu, quyền truy cập và kiểm thử trước khi phát hành.
5. Áp dụng PbD trong **thu thập tối thiểu, xử lý đúng mục đích, phân quyền, minh bạch, quản lý bên thứ ba, lưu giữ/xóa, AI và thực hiện quyền của chủ thể dữ liệu**.
6. Nhận diện các rủi ro, trade-off, trách nhiệm liên phòng ban và thời điểm cần **PIA/DPIA** theo bối cảnh.

## 2. Vì sao cần Privacy by Design?

Một tính năng có thể hoạt động đúng yêu cầu nghiệp vụ nhưng vẫn tạo rủi ro quyền riêng tư do **mặc định, dữ liệu phụ trợ, bản sao hoặc mục đích mới**. Những rủi ro ấy thường khó khắc phục khi sản phẩm đã lan rộng.

| Quyết định ban đầu | Hệ quả nếu không xét quyền riêng tư | Cơ hội đưa PbD vào |
|---|---|---|
| Form đăng ký yêu cầu mọi trường có thể hữu ích sau này. | Thu quá mức; khó giải thích vì sao cần số điện thoại, ngày sinh hoặc địa chỉ. | Chỉ lấy trường cần cho mục đích hiện tại, thu thêm theo thời điểm phù hợp. |
| API trả về object người dùng đầy đủ, frontend chỉ hiển thị vài trường. | Dữ liệu thừa vẫn tới client và có thể bị lưu trong cache/log. | Thiết kế response theo mục đích và quyền; mặc định loại trường không cần. |
| SDK ghi toàn bộ sự kiện hành vi. | Theo dõi vượt kỳ vọng, dữ liệu khó quản lý và chia sẻ cho nhiều bên. | Rà soát mục đích và dữ liệu từng event trước khi kích hoạt. |
| Kho dữ liệu giữ bản sao vô thời hạn “để phân tích sau”. | Dữ liệu tích lũy, khó xóa và khó nhận diện nơi đang được xử lý. | Lịch lưu giữ, quản lý data lineage, biện pháp tổng hợp và giới hạn định danh. |
| Tạo nút “Xóa tài khoản” nhưng không thiết kế downstream. | UI biến mất, dữ liệu còn trong BI, nhà cung cấp hoặc bản sao lưu. | Thiết kế quy trình xóa và đối soát từ đầu, có ngoại lệ hợp lệ. |
| Thêm tính năng AI dùng dữ liệu đã thu cho mục đích khác. | Tái sử dụng ngoài phạm vi, suy luận sai hoặc gây tác động đáng kể. | Đánh giá mục đích mới, tính cần thiết, rủi ro, quyền và cơ chế giải thích trước khi triển khai. |

**Chi phí sửa sau** có thể bao gồm thay đổi schema, tách luồng gửi dữ liệu, tìm các bản sao đã mất dấu, sửa hợp đồng đối tác và giải quyết khiếu nại của cá nhân. Thiết kế sớm không loại bỏ mọi rủi ro, nhưng giúp tránh **những quyết định khó đảo ngược** và giảm phụ thuộc vào xử lý sự cố sau khi xảy ra.

### PbD không phải “thêm một checkbox”

Một checkbox đồng ý không khắc phục được việc API trả dư dữ liệu, quyền truy cập không được giới hạn, dữ liệu tồn tại lâu hơn cần thiết hoặc hệ thống không có cách xóa. Đồng ý — khi là căn cứ phù hợp — chỉ là **một phần** của cách xử lý; các nguyên tắc khác như tối thiểu hóa, giới hạn mục đích, an toàn và minh bạch vẫn cần được xem xét.

## 3. Privacy by Design bắt đầu ở đâu và kéo dài đến đâu?

PbD nên bắt đầu ngay khi nhóm thảo luận **một nhu cầu sản phẩm hoặc hoạt động xử lý**, không đợi giai đoạn kiểm thử pháp lý cuối cùng.

~~~mermaid
flowchart LR
    A["Ý tưởng / mục tiêu"] --> B["Xác định mục đích và bối cảnh"]
    B --> C["Đánh giá dữ liệu cần thiết và rủi ro"]
    C --> D["Thiết kế kiến trúc, UX, mặc định"]
    D --> E["Triển khai kiểm soát và data contract"]
    E --> F["Kiểm thử, rà soát và phê duyệt"]
    F --> G["Vận hành, giám sát và thực hiện quyền"]
    G --> H["Rà soát lưu giữ, xóa hoặc ngừng xử lý"]
    H -->|"Mục đích / công nghệ thay đổi"| B
~~~

Ba lớp công việc cùng hiện diện:

1. **Tổ chức** xác định mục đích, căn cứ, vai trò, mức rủi ro và người chịu trách nhiệm.
2. **Sản phẩm và kỹ thuật** hiện thực hóa mục đích bằng cách giới hạn dữ liệu, người nhận, quyền, mặc định và luồng dữ liệu.
3. **Vận hành** kiểm tra sự thật trong hệ thống, xử lý yêu cầu cá nhân, theo dõi lỗi đồng bộ, thời hạn và thay đổi.

Vì vậy, một tài liệu PbD được phê duyệt nhưng hệ thống thực tế vẫn ghi dữ liệu ngoài phạm vi là **chưa hoàn tất**. Ngược lại, một thư viện mã hóa tốt không tự chứng minh hoạt động xử lý có mục đích hoặc căn cứ phù hợp.

## 4. Bảy nguyên tắc nền tảng của Privacy by Design

Khung Privacy by Design do **Ann Cavoukian** phổ biến thường được trình bày bằng **bảy nguyên tắc nền tảng**. Đây là một **khung hướng dẫn thiết kế**; khi đưa vào thực tế cần chuyển thành yêu cầu, quy trình và kiểm tra có thể thực thi.

| Nguyên tắc | Ý nghĩa ngắn | Câu hỏi thiết kế |
|---|---|---|
| **1. Proactive not Reactive; Preventative not Remedial** | Chủ động phòng ngừa thay vì chỉ chữa hậu quả. | Trước khi phát hành, rủi ro lớn nhất và cách ngăn nó là gì? |
| **2. Privacy as the Default Setting** | Cấu hình mặc định có mức bảo vệ phù hợp, không buộc người dùng phải tự tìm cách giảm thu thập dư thừa. | Nếu người dùng không thay đổi cài đặt, hệ thống xử lý những gì? |
| **3. Privacy Embedded into Design** | Quyền riêng tư là yêu cầu của kiến trúc và quy trình, không phải phần phụ thêm. | Có tiêu chí chấp nhận trong backlog, schema, API và kiểm thử không? |
| **4. Full Functionality — Positive-Sum, not Zero-Sum** | Tìm giải pháp đáp ứng chức năng và quyền riêng tư, thay vì mặc định phải hy sinh một bên. | Có thể đạt mục đích bằng cách ít xâm phạm hơn không? |
| **5. End-to-End Security — Full Lifecycle Protection** | Bảo vệ dữ liệu trong toàn vòng đời từ thu, dùng, lưu, chia sẻ tới kết thúc. | Dữ liệu còn ở hệ thống phụ, đối tác, backup sau khi mục đích chấm dứt không? |
| **6. Visibility and Transparency — Keep it Open** | Cách xử lý cần minh bạch và có thể kiểm chứng. | Cá nhân và người có trách nhiệm có thể biết hệ thống thực sự đang làm gì không? |
| **7. Respect for User Privacy — Keep it User-Centric** | Thiết kế theo quyền, kỳ vọng hợp lý và khả năng hành động của cá nhân. | Người dùng có thể hiểu, lựa chọn và thực hiện quyền qua kênh phù hợp không? |

### 4.1. Chủ động và phòng ngừa

Phát hiện rủi ro ngay trong **product discovery**, rà soát nhà cung cấp, thiết kế dữ liệu và threat modeling. Nếu sản phẩm mới dự kiến hiển thị điểm học cho quản lý doanh nghiệp, cần xác định **đúng chương trình, người nhận, thẩm quyền và tác động** trước khi tạo màn hình báo cáo. Đợi tới khi xuất nhầm hồ sơ B2C của người học mới thêm bộ lọc tenant là phản ứng muộn.

### 4.2. Quyền riêng tư theo mặc định

Nếu cá nhân chưa chọn tham gia một hoạt động tùy chọn cần đồng ý, không tự bật tracking đó trong trường hợp luật yêu cầu hành động khẳng định. Một tài khoản mới không nên tự công khai hồ sơ rộng hơn mức cần thiết. **Mặc định** còn áp dụng cho thời hạn, mức chia sẻ, quyền xem, xuất dữ liệu, độ chi tiết của log và kết nối bên thứ ba.

### 4.3. Tích hợp vào thiết kế

Product requirement cần chỉ rõ mục đích và dữ liệu; UI thể hiện thông tin và lựa chọn; backend bảo vệ quyền; database và warehouse quản lý phạm vi; DevOps triển khai cấu hình an toàn; quy trình xóa bao phủ nơi dữ liệu tồn tại. Nếu chỉ có một dòng “tuân thủ privacy” ở cuối ticket, khó kiểm chứng yêu cầu đã đi vào kiến trúc.

### 4.4. Lợi ích cộng hưởng, không mặc định đánh đổi bằng không

Ví dụ muốn phân tích lỗi nộp bài, nhóm kỹ thuật có thể dùng mã lỗi, phiên bản ứng dụng và mã tương quan có thời hạn thay cho nội dung câu trả lời và ảnh màn hình đầy đủ. Vẫn chẩn đoán được nhiều sự cố mà giảm dữ liệu riêng tư. Nhưng **positive-sum không có nghĩa mọi trade-off đều biến mất**: cần đánh giá chính xác, an toàn, chi phí và tính tương xứng khi lựa chọn biện pháp.

### 4.5. Bảo vệ trọn vòng đời

Dữ liệu không chỉ cần được bảo vệ lúc truyền và lưu. Phải thiết kế việc **thu đúng, dùng đúng, phân quyền, kiểm soát sao chép, lưu đến đúng hạn, xóa/hạn chế/ẩn danh khi phù hợp**, đồng thời có cơ chế khôi phục sau sự cố mà không vô tình phục hồi dữ liệu đã phải ngừng xử lý.

### 4.6. Minh bạch và có thể kiểm chứng

Lời thông báo cần khớp request API, log, bên nhận và hành vi xử lý. Cần có hồ sơ mục đích, danh mục dữ liệu, quyết định thiết kế, kiểm thử và sự kiện vận hành phù hợp; **minh bạch không đồng nghĩa công khai bí mật bảo mật hoặc hồ sơ cá nhân của người khác**.

### 4.7. Tôn trọng cá nhân

Người dùng cần biết vì sao dữ liệu được thu, có lựa chọn nào, cách truy cập/sửa/xóa hoặc phản đối khi quyền áp dụng, và cách nhận phản hồi. Trải nghiệm không nên dùng dark patterns để ép người dùng bật mục đích tùy chọn; các nhóm cần hỗ trợ tiếp cận cũng phải có kênh phù hợp.

## 5. Phân biệt Privacy by Design, Privacy by Default và các khái niệm lân cận

| Khái niệm | Trọng tâm | Ví dụ | Không thay thế cho |
|---|---|---|---|
| **Privacy by Design** | Toàn bộ quá trình đưa quyền riêng tư vào quyết định, kiến trúc và vận hành. | Thiết kế nhắc học với dữ liệu tối thiểu, phân quyền, thời hạn và cách thực hiện quyền ngay từ đầu. | Việc xác định căn cứ pháp lý và các nghĩa vụ áp dụng. |
| **Privacy by Default** | Những gì xảy ra khi người dùng không chủ động thay đổi cài đặt. | Hồ sơ không tự công khai; SDK tùy chọn chỉ hoạt động khi điều kiện cần thiết đã được đáp ứng. | Quy trình đánh giá toàn vòng đời. |
| **Security by Design** | Tính bí mật, toàn vẹn, sẵn sàng và an toàn của hệ thống. | Xác thực, chống xâm nhập, mã hóa, quản lý khóa. | Câu hỏi dữ liệu có thực sự cần được thu hay tái sử dụng không. |
| **Data minimization** | Dữ liệu phải phù hợp, liên quan và giới hạn ở mức cần thiết cho mục đích. | Không yêu cầu GPS khi chỉ cần lưu tiến độ học. | Toàn bộ yêu cầu về minh bạch, căn cứ và quyền. |
| **Purpose limitation** | Mục đích đủ rõ; kiểm soát việc dùng dữ liệu vượt mục đích đã xác định. | Không dùng log an toàn để chấm điểm nhân viên nếu chưa có đánh giá riêng. | Việc bảo vệ an toàn hoặc xác định thời hạn lưu. |
| **Privacy notice** | Giải thích cho cá nhân hoạt động xử lý và quyền/lựa chọn. | Bảng mục đích–dữ liệu–thời hạn–bên nhận. | Kiểm soát kỹ thuật nếu hệ thống làm khác thông báo. |
| **Privacy Impact Assessment (PIA) / DPIA** | Đánh giá tác động và rủi ro của hoạt động xử lý theo phạm vi/pháp luật. | Xem rủi ro khi tạo điểm dự đoán bỏ học và chuyển cho quản lý doanh nghiệp. | Việc thực thi biện pháp được đề xuất. |
| **Privacy by Policy / compliance paperwork** | Quy định, chính sách, chứng cứ quản trị. | Mẫu đánh giá hoặc thủ tục xử lý dữ liệu. | Việc thực sự gắn kiểm soát vào sản phẩm. |

**Tình huống:** mã hóa toàn bộ log GPS bằng thuật toán mạnh. Đây có thể là biện pháp **Security by Design**, nhưng nếu ứng dụng học không cần GPS và vẫn thu liên tục, hoạt động có thể **không đáp ứng mục tiêu tối thiểu hóa**. Privacy by Design hỏi câu “có cần GPS không?” **trước** câu “nên mã hóa GPS thế nào?”.

## 6. Từ nguyên tắc đến yêu cầu thiết kế có thể kiểm thử

Một câu chuyện người dùng nên có **yêu cầu nghiệp vụ, dữ liệu cần thiết, giới hạn và tiêu chí chấp nhận**.

### Ví dụ yêu cầu chưa có PbD

> “Là học viên, tôi muốn hệ thống nhớ vị trí bài gần nhất để tôi học tiếp thuận tiện.”

Yêu cầu này chưa nói sẽ thu dữ liệu gì, đồng bộ với ai, giữ bao lâu hoặc xử lý thế nào khi người học đóng tài khoản.

### Viết lại thành yêu cầu có kiểm soát

**Mục đích:** lưu bài học gần nhất cho đúng tài khoản/khóa đang tham gia.  
**Dữ liệu cần thiết:** mã học viên nội bộ, mã khóa, mã bài gần nhất, trạng thái tiến độ nếu cần.  
**Không mặc định thu:** địa chỉ nhà, số điện thoại, vị trí GPS, chuỗi thao tác chuột từng giây.  
**Người nhận:** dịch vụ tiến độ và những thành phần được phân quyền để phục vụ tính năng.  
**Thời hạn:** phải gắn quy tắc đã được phê duyệt theo vòng đời khóa/tài khoản và nghĩa vụ hợp lệ; không tự đặt con số.  
**Quyền:** có cách tra cứu, sửa sai và xử lý yêu cầu xóa theo phạm vi thực tế.

### Acceptance criteria ví dụ

- **AC-01:** Khi người học lưu vị trí bài, API chỉ chấp nhận trường nằm trong schema được phê duyệt.
- **AC-02:** Tài khoản của người A không được đọc hoặc ghi tiến độ của người B, kể cả khi client sửa mã học viên trong request.
- **AC-03:** API trả kết quả hiển thị không chứa email, điện thoại, ngày sinh hoặc trường hồ sơ không cần thiết.
- **AC-04:** SDK và event liên quan không tự ghi nội dung bài làm hoặc clickstream chi tiết chỉ để lưu bài gần nhất.
- **AC-05:** Dữ liệu được gắn với purpose ID, Owner và quy tắc lưu giữ đã xác định.
- **AC-06:** Có quy trình đối soát xóa hoặc hạn chế xử lý khi điều kiện áp dụng, bao gồm bản sao có liên quan.
- **AC-07:** Người dùng có thông tin dễ hiểu về dữ liệu được dùng và cách yêu cầu hỗ trợ khi tiến độ sai.
- **AC-08:** Thêm trường, bên nhận hoặc mục đích mới phải kích hoạt review thích hợp trước phát hành.

**Các AC này là ví dụ thiết kế**, không tự kết luận một hệ thống đáp ứng pháp luật. Chúng phải được gắn với mục đích và chế độ pháp lý đã xác minh, không dùng như checklist chung cho mọi tính năng.

## 7. Mô hình tư duy: Purpose → Data → Flow → Risk → Control → Evidence

Một cách thực hành PbD là đi từ **mục đích** đến **bằng chứng**. Nếu bắt đầu từ công nghệ (“cài SDK nào?”, “dùng kho dữ liệu nào?”), đội phát triển dễ thu quá mức trước khi xác định nhu cầu.

~~~mermaid
flowchart TD
    A["PURPOSE: mục đích cụ thể"] --> B["DATA: dữ liệu và mức chi tiết cần thiết"]
    B --> C["FLOW: nguồn, hệ thống, người nhận, bản sao"]
    C --> D["RISK: tác động và tình huống sử dụng sai"]
    D --> E["CONTROL: UX, access, minimization, retention, rights"]
    E --> F["EVIDENCE: test, log phù hợp, quyết định và đối soát"]
    F --> G{"Mục đích hoặc điều kiện thay đổi?"}
    G -->|"Có"| A
    G -->|"Không"| H["Duy trì giám sát và rà soát định kỳ"]
~~~

### Sáu câu hỏi trước khi chọn công nghệ

1. **Purpose:** chức năng phải tạo ra kết quả nào, cho ai, trong điều kiện nào?
2. **Data:** cần trường nào, ở độ chi tiết, tần suất và khoảng thời gian nào?
3. **Flow:** dữ liệu đến từ ai, được xử lý ở đâu, đi đến bên nào, tạo ra bản sao/dữ liệu suy luận nào?
4. **Risk:** điều gì xảy ra nếu lộ dữ liệu, suy luận sai, chia sẻ sai người, giữ quá lâu hoặc người dùng không thể thực hiện quyền?
5. **Control:** biện pháp thiết kế, phân quyền, mặc định, giao diện, hợp đồng, lưu giữ và quyền nào làm giảm rủi ro?
6. **Evidence:** kiểm tra nào chứng minh biện pháp có hiệu lực trong bản phát hành thực tế?

**Đừng bỏ qua căn cứ và luật áp dụng:** việc có một mục đích hợp lý và kiểm soát tốt không tự chứng minh được phép xử lý. Đánh giá căn cứ, tính minh bạch và nghĩa vụ bổ sung cần được thực hiện xuyên suốt.

## 8. Tối thiểu hóa dữ liệu từ giai đoạn yêu cầu

**Data minimization** không chỉ là giảm số cột trong database. Cần giảm **loại dữ liệu, số chủ thể/bản ghi, độ chi tiết, thời gian thu, tần suất, mức định danh, người nhận, bản sao và thời hạn tồn tại**.

| Chiều cần xem | Phương án ít xâm phạm hơn | Ví dụ |
|---|---|---|
| **Trường dữ liệu** | Bỏ trường không ảnh hưởng kết quả chức năng. | Không hỏi ngày sinh để khôi phục vị trí bài học gần nhất. |
| **Số bản ghi** | Chỉ xử lý đối tượng nằm trong phạm vi. | Báo cáo B2B chỉ tính học viên thuộc chương trình doanh nghiệp được ủy quyền. |
| **Độ chi tiết** | Dùng trạng thái hoặc khoảng giá trị khi đủ. | Dùng “đã hoàn tất/chưa hoàn tất” khi không cần điểm từng câu. |
| **Tần suất** | Ghi sự kiện có ý nghĩa, không theo dõi liên tục. | Sự kiện nộp bài thay vì ghi từng thao tác gõ phím. |
| **Thời gian quan sát** | Chỉ dùng cửa sổ thời gian liên quan. | Dữ liệu chẩn đoán giới hạn kỳ phát sinh lỗi khi phù hợp. |
| **Mức định danh** | Dùng mã nội bộ, tổng hợp hoặc kỹ thuật giảm định danh. | Dashboard xu hướng tổng quan không cần email mỗi người. |
| **Bên nhận và truy cập** | Hạn chế đội hoặc dịch vụ có thể đọc dữ liệu. | Nhà cung cấp email chỉ nhận những trường cần cho việc gửi thông báo. |
| **Bản sao và lưu giữ** | Kiểm soát BI, cache, file xuất, tập huấn luyện và lịch xóa. | Không nhân bản toàn bộ hồ sơ sang môi trường thử nghiệm. |

**Lưu ý:** giả danh, mã hóa hoặc băm dữ liệu có thể hỗ trợ giảm rủi ro nhưng **không tự biến dữ liệu thành ẩn danh**; một mã ổn định vẫn có thể liên kết tới người học. Việc giảm dữ liệu phải được đánh giá đối với **mục đích cụ thể**; không phải lúc nào ít trường hơn cũng cho kết quả chính xác hoặc công bằng hơn, đặc biệt khi đánh giá rủi ro mô hình.

## 9. Privacy by Default trên giao diện và hành trình người dùng

**Mặc định** là lựa chọn đã có hiệu lực trước khi cá nhân thao tác. Đội thiết kế cần mô tả trạng thái ban đầu của từng nhóm xử lý.

### Ví dụ hành trình đăng ký LearnHub

**Thiết kế có vấn đề:** người học tạo tài khoản, ô nhận bản tin được đánh dấu sẵn, SDK analytics tùy chọn đã tải, hồ sơ cá nhân công khai rộng và biểu mẫu bắt buộc có số điện thoại dù đăng nhập bằng email.

**Hướng cải thiện:** tách việc tạo tài khoản khỏi lựa chọn nhận quảng cáo; chỉ thu thông tin cần cho chức năng đã xác định; đánh giá việc kích hoạt SDK theo quy định áp dụng; mặc định hiển thị hồ sơ theo phạm vi cần thiết; nêu rõ lựa chọn và kênh đổi.

| Cấu hình | Câu hỏi kiểm tra | Kiểm soát minh họa |
|---|---|---|
| **Marketing** | Bản tin tùy chọn có được gắn nhầm với điều kiện tài khoản? | Lựa chọn riêng, tôn trọng từ chối/rút lại khi hoạt động dựa trên đồng ý. |
| **Theo dõi/SDK** | Có truyền dữ liệu trước khi đáp ứng điều kiện xử lý? | Chặn tracker thuộc phạm vi cần lựa chọn, kiểm tra network request thực tế. |
| **Hiển thị hồ sơ** | Ai xem được khi mới tạo tài khoản? | Mặc định hạn chế người nhận, cho mở rộng có chủ đích khi phù hợp. |
| **Thông báo nội bộ** | Có gửi nội dung nhạy cảm qua email/push hiển thị ngoài màn hình? | Chỉ gửi thông báo tối thiểu, mở nội dung chi tiết sau xác thực. |
| **Quyền tổ chức B2B** | Quản trị viên mới có thể xem cả lịch sử cá nhân không? | Scope theo tenant/chương trình, phân quyền từng nhóm dữ liệu. |
| **Xuất dữ liệu** | Bản xuất có chứa cột thừa do mặc định “SELECT *”? | Chỉ xuất tập trường cần thiết cho mục đích có quyền. |

Không nên hiểu Privacy by Default thành “mọi thứ đều tắt bất kể chức năng”. Nếu người dùng chủ động yêu cầu một dịch vụ, những thao tác dữ liệu **thật sự cần thiết và có căn cứ phù hợp** vẫn có thể được thực hiện. Điều quan trọng là **không mở rộng thu thập hoặc chia sẻ vượt nhu cầu và điều kiện** trong cài đặt ban đầu.

## 10. Kiến trúc: đưa quyền riêng tư vào ranh giới hệ thống

Mỗi kết nối dữ liệu tạo thêm nơi cần kiểm soát. Khi vẽ sơ đồ, đừng chỉ ghi “User → Backend → Database”. Hãy thể hiện **nguồn dữ liệu, mục đích, mức định danh, dịch vụ nhận, môi trường, bản sao và thời gian giữ**.

~~~mermaid
flowchart LR
    U["Người học"] --> WEB["Web/App: biểu mẫu và lựa chọn"]
    WEB --> AUTH["Auth: dữ liệu cần cho xác thực"]
    WEB --> LEARN["Learning: tiến độ tối thiểu"]
    LEARN --> DB["Learning DB"]
    LEARN --> EVT["Event theo schema giới hạn"]
    EVT --> BI["BI tổng hợp/giảm định danh khi phù hợp"]
    WEB --> PREF["Preference: trạng thái lựa chọn"]
    PREF --> MAIL["Email service: chỉ dữ liệu cần gửi"]
    DB --> RET["Retention/rights workflow"]
    BI --> RET
    MAIL --> RET
    AUTH --> RET
    RET --> AUDIT["Bằng chứng thực thi có giới hạn"]
~~~

### Ranh giới cần xác định

- **Giữa tenant B2B và tài khoản B2C:** cùng một người có thể dùng chung email nhưng không có nghĩa lịch sử tự mua được đưa vào báo cáo doanh nghiệp.
- **Giữa dịch vụ nghiệp vụ và logging:** log chẩn đoán không nên mặc định nhận request body có thông tin cá nhân.
- **Giữa production và thử nghiệm:** môi trường test nên ưu tiên dữ liệu giả/tổng hợp; việc sao chép dữ liệu production phải được kiểm soát và có lý do.
- **Giữa hệ thống chính và kho phân tích:** trường gốc, dẫn xuất và tập kết hợp cần mục đích, phân quyền và vòng đời riêng.
- **Giữa tổ chức và vendor:** bên xử lý theo chỉ dẫn không mặc nhiên được sử dụng dữ liệu cho mục đích độc lập.

### Hỏi trước khi tạo một bản sao

“Bản sao này dùng để làm gì? Có cần định danh không? Ai đọc được? Có thời hạn hoặc tiêu chí xóa không? Nếu người dùng yêu cầu quyền, có tìm và xử lý được nó không? Khi khôi phục từ backup, quyết định xóa cũ có được áp dụng lại không?”.

## 11. Data contract và API: thiết kế chống dư dữ liệu

Một UI chỉ hiển thị tiến độ 60% nhưng API trả email, điện thoại, điểm chi tiết và ticket hỗ trợ thì **vẫn có xử lý và truyền dữ liệu thừa**.

### Ví dụ phản hồi API không tối thiểu

~~~json
{
  "learner_id": "LRN-401",
  "email": "hocvien@example.org",
  "phone": "0900000000",
  "birth_date": "1997-04-12",
  "home_address": "Dia chi chi tiet",
  "course_id": "PRIV-101",
  "course_title": "Data Privacy",
  "last_lesson_id": "L08",
  "completion_percent": 60,
  "support_notes": "..."
}
~~~

### Ví dụ phản hồi theo mục đích tiếp tục học

~~~json
{
  "course_id": "PRIV-101",
  "course_title": "Data Privacy",
  "last_lesson_id": "L08",
  "completion_percent": 60
}
~~~

Đây là **dữ liệu giả định**. Người học đã được xác định trong ngữ cảnh phiên truy cập an toàn; backend **không dựa vào mã do client tự nhập để truy xuất tiến độ người khác**. Khi tính năng khác cần trường khác, nên thiết kế hợp đồng dữ liệu riêng và đánh giá mục đích.

### Các kiểm soát nên có ở API

1. **Allowlist trường đầu vào/đầu ra** theo thao tác, tránh serialize toàn bộ object.
2. **Authorization theo bản ghi, tenant và mục đích** ở backend, không chỉ ẩn nút trên UI.
3. **Validation và chống mass assignment**: client không được cập nhật trường nội bộ ngoài phạm vi.
4. **Giảm dữ liệu trong lỗi/log**: không trả stack trace có thông tin riêng tư hoặc token.
5. **Giới hạn dữ liệu event**: subscriber mới phải qua review nếu muốn dùng trường hoặc mục đích khác.
6. **Retention và xóa có kiểm soát** theo nguồn và bản sao, kể cả cache/search index.
7. **Kiểm thử hồi quy** khi thêm cột hoặc nâng phiên bản API.

**Chỉ thay đổi giao diện chưa đủ.** Phải xác minh JSON trả về thực tế, log ở gateway/APM, event bus và tập dữ liệu downstream.

## 12. Ví dụ data contract theo mục đích

Một mô tả nội bộ giúp nối quyết định thiết kế với kiểm thử. Tên trường và mã trong mẫu chỉ nhằm minh họa:

~~~yaml
contract_id: LEARN-PROGRESS-V1
service_name: SECURITY_DATA_PROTECTION_PRIVACY
processing_purpose:
  id: RESUME_LEARNING
  description: allow_learner_to_resume_last_lesson
status: DRAFT_REQUIRES_REVIEW
subject_group: registered_learners
data_fields:
  learner_ref:
    required: true
    justification: associate_state_with_correct_account
  course_ref:
    required: true
    justification: identify_course
  last_lesson_ref:
    required: true
    justification: identify_resume_point
  completion_state:
    required: conditional
    justification: determine_if_lesson_is_complete
excluded_by_default:
  - precise_location
  - phone_number
  - home_address
  - raw_keystroke_events
allowed_consumers:
  - learning_progress_service
retention_policy_ref: TO_BE_APPROVED
access_policy_ref: APPROVED_SCOPED_ACCESS
rights_workflow_ref: PRIVACY_REQUESTS
review_triggers:
  - new_field
  - new_consumer
  - purpose_change
  - retention_change
~~~

**Quan trọng:** `TO_BE_APPROVED` và `DRAFT_REQUIRES_REVIEW` không phải trạng thái phê duyệt; chúng nhắc rằng thời hạn, căn cứ và trách nhiệm cần được xác nhận. Không dùng YAML này như một chính sách pháp lý hoặc cấu hình sản xuất nguyên xi.

### Một yêu cầu dữ liệu không được “hợp pháp hóa” chỉ bằng metadata

Gắn nhãn `purpose_id` và `retention_policy_ref` giúp kiểm soát, nhưng **không chứng minh** bản thân mục đích hợp pháp hoặc thời hạn phù hợp. Người có trách nhiệm phải đánh giá điều kiện thực tế, sau đó kiểm soát kỹ thuật mới có ý nghĩa.

## 13. Phân quyền và ngăn truy cập chéo ngữ cảnh

Một trong những lỗi thiết kế quyền riêng tư phổ biến là chỉ kiểm tra người gọi “đã đăng nhập” thay vì kiểm tra **được phép xem dữ liệu nào để làm gì**.

| Nhóm truy cập | Có thể cần xem | Không mặc định được xem |
|---|---|---|
| **Học viên** | Tiến độ và lựa chọn của chính họ, theo chính sách dịch vụ. | Tiến độ, ticket và dữ liệu giao dịch của người khác. |
| **Quản trị viên doanh nghiệp A** | Kết quả những khóa thuộc chương trình A, trong phạm vi quyền được xác định. | Khóa người học tự mua, dữ liệu thuộc doanh nghiệp B hoặc ticket riêng tư. |
| **Support** | Trạng thái/ticket tối thiểu để xử lý yêu cầu. | Toàn bộ lịch sử học, hồ sơ thanh toán hoặc dữ liệu nhạy cảm ngoài nhu cầu. |
| **Data analyst** | Dữ liệu phân tích đã giảm trường/định danh phù hợp. | Bảng ánh xạ danh tính hoặc nội dung riêng tư khi chỉ cần số liệu tổng hợp. |
| **Security/Incident Response** | Log và bằng chứng cần cho nhiệm vụ bảo vệ. | Quyền sử dụng log cho mục đích nhân sự hoặc tiếp thị chưa được đánh giá. |
| **Nhà cung cấp email** | Địa chỉ nhận, nội dung và mã liên quan đến thông báo phải gửi. | Điểm kiểm tra, địa chỉ nhà hoặc danh sách học viên toàn hệ thống. |

**Vai trò theo luật và quyền kỹ thuật khác nhau.** RBAC/ABAC giúp thực thi chính sách truy cập, nhưng không tự quyết định controller/processor hay căn cứ xử lý. Mỗi quyền cần liên kết với **mục đích, nhiệm vụ, dữ liệu và bối cảnh**, đồng thời có lịch rà soát.

### Test quan trọng

Gửi request từ một tài khoản doanh nghiệp A nhưng thay `tenant_id` hoặc `learner_id` thành dữ liệu B. Hệ thống phải kiểm tra quyền ở backend và từ chối truy cập ngoài phạm vi, thay vì chỉ lọc trong frontend.

## 14. Transparency by Design: giải thích đúng với sản phẩm

Người dùng cần biết **dữ liệu nào, vì sao, ai nhận, trong bao lâu và họ có thể làm gì** theo điều kiện áp dụng. Thông báo quyền riêng tư thường phải được kết hợp với thông tin tại điểm tương tác, không chỉ nằm ở cuối website.

### Thông báo ở nơi cần thiết

| Điểm tương tác | Giải thích ngắn nên làm rõ | Đường chi tiết |
|---|---|---|
| **Tạo tài khoản** | Mục đích thu email và trường cần thiết; lựa chọn tiếp thị nếu có. | Mô tả dữ liệu, căn cứ, bên nhận, lưu giữ và quyền. |
| **Bật cá nhân hóa** | Dữ liệu học tập nào dùng để tạo gợi ý và tính năng có điều kiện gì. | Mô tả dữ liệu suy luận, rủi ro, người nhận và lựa chọn/đường quyền. |
| **Nhận khóa doanh nghiệp** | Dữ liệu tiến độ nào có thể được báo cáo cho doanh nghiệp. | Phạm vi chương trình, vai trò và trách nhiệm các bên. |
| **Đăng ticket hỗ trợ** | Dữ liệu cần để xử lý và lưu giữ theo tiêu chí nào. | Kênh liên hệ và yêu cầu quyền. |
| **Đóng tài khoản** | Dữ liệu nào có thể được xóa, còn giữ theo căn cứ hợp lệ nào. | Quy trình yêu cầu, ngoại lệ, thời hạn/tiêu chí và trạng thái. |

Nội dung cần **dễ hiểu, nhất quán và đúng thực tế**. Nếu nói “chúng tôi không chia sẻ dữ liệu với đối tác” trong khi có nhà cung cấp xử lý dữ liệu theo chỉ dẫn, lời giải thích có thể gây hiểu lầm; phải mô tả đúng vai trò, phạm vi và cách chia sẻ.

**Minh bạch không có nghĩa buộc người dùng đồng ý với mọi hoạt động.** Thông báo, hợp đồng, căn cứ xử lý và sự đồng ý có chức năng khác nhau; khi sự đồng ý thực sự cần, phải thiết kế lựa chọn riêng theo điều kiện của pháp luật áp dụng.

## 15. Consent và choice by Design: lựa chọn có ý nghĩa

Khi một hoạt động dựa trên sự đồng ý, thiết kế cần đáp ứng điều kiện tương ứng — có thể gồm **tự nguyện, cụ thể, có thông tin, hành động thể hiện ý chí, bằng chứng và khả năng rút lại** theo chế độ pháp luật.

### Một tình huống dễ gây lỗi

Form tạo tài khoản ghi “Tôi đồng ý nhận thông báo dịch vụ, quảng cáo, phân tích hành vi và chia sẻ dữ liệu cho mọi đối tác” trong một checkbox bắt buộc. Người học không thể biết mình có thể từ chối hoạt động nào, hệ thống cũng không quản lý được mục đích riêng.

### Cách thiết kế tốt hơn

- **Phân loại hoạt động** theo mục đích và căn cứ thực sự, không giả định mọi xử lý đều dựa trên đồng ý.
- **Tách lựa chọn tùy chọn** khi có ranh giới khác biệt thực chất; không buộc chấp nhận mục đích không liên quan trong trường hợp luật không cho phép.
- **Trình bày thông tin trước quyết định**, dùng nhãn trung tính và tránh đánh dấu trước trong trường hợp cần hành động khẳng định.
- **Lưu trạng thái theo purpose ID và phiên bản**, không dùng một boolean cho mọi mục đích.
- **Kiểm tra trạng thái ở backend** trước hành động phụ thuộc đồng ý, kể cả email đã nằm trong hàng đợi.
- **Rút đồng ý được đồng bộ** đến nhà cung cấp và pipeline liên quan, đồng thời phân biệt dữ liệu còn căn cứ giữ độc lập hợp lệ.

| Trạng thái minh họa | Ý nghĩa | Kiểm soát |
|---|---|---|
| `NOT_ASKED` | Chưa có lựa chọn phù hợp. | Không tự coi là `GRANTED`. |
| `DECLINED` | Đã từ chối mục đích tương ứng. | Tôn trọng và không gây áp lực lặp lại. |
| `GRANTED` | Có sự kiện đồng ý trong phạm vi/điều kiện đã đánh giá. | Kiểm tra mục đích, phiên bản và hiệu lực. |
| `WITHDRAWN` | Đã rút sự đồng ý. | Dừng hoạt động phụ thuộc sự đồng ý và đồng bộ các điểm xử lý. |
| `REVIEW_REQUIRED` | Mục đích hoặc điều kiện đã thay đổi. | Không tự áp đồng ý cũ cho xử lý mới. |

Enum là **gợi ý thiết kế**, không phải quy định pháp lý; điều kiện hiệu lực và quyền của người dùng phải được xác minh theo hoạt động.

## 16. Quyền của chủ thể dữ liệu được thiết kế vào hệ thống

Privacy by Design không dừng ở việc ghi “người dùng có quyền truy cập, sửa, xóa” trong thông báo. Cần có **kênh tiếp nhận, xác minh, tìm dữ liệu, định tuyến, thực thi, đối soát và phản hồi**.

~~~mermaid
flowchart TD
    A["Người dùng yêu cầu quyền / thay đổi lựa chọn"] --> B["Kênh tiếp nhận và mã yêu cầu"]
    B --> C["Xác minh danh tính/thẩm quyền tương xứng"]
    C --> D["Đánh giá quyền, căn cứ, phạm vi và ngoại lệ"]
    D --> E["Danh mục dữ liệu và hệ thống liên quan"]
    E --> F["Hệ thống chính"]
    E --> G["BI, cache, dữ liệu dẫn xuất"]
    E --> H["Đối tác / bên xử lý"]
    E --> I["Backup theo quy trình"]
    F --> J["Đối soát kết quả và bằng chứng"]
    G --> J
    H --> J
    I --> J
    J --> K["Phản hồi đúng phạm vi và trạng thái"]
~~~

### Những yêu cầu thiết kế cần có

1. **Điểm tiếp nhận dễ tìm** và phương án cho người không còn đăng nhập được.
2. **Xác minh tương xứng** trước khi cung cấp hoặc thay đổi dữ liệu nhạy cảm, không buộc tải giấy tờ tùy thân cho mọi câu hỏi.
3. **Data inventory/lineage** cho biết dữ liệu của chủ thể nằm ở đâu, kể cả dữ liệu suy luận khi liên quan.
4. **Quy tắc quyền và ngoại lệ** theo luật áp dụng, không “xóa hết ngay” hoặc “từ chối hết” bằng một nút.
5. **Workflow có Owner và hạn**, phân biệt đã nhận, đang xử lý, hoàn tất một phần, hoàn tất có bằng chứng.
6. **Đồng bộ nhà cung cấp và bản sao**, có xử lý lỗi và đối soát.
7. **Nhật ký tối thiểu** để chứng minh quá trình mà không tạo một kho tài liệu xác minh tồn tại vô thời hạn.

**Ví dụ:** người học rút đồng ý nhận bản tin. Tính năng học vẫn có thể cần xử lý tiến độ trên căn cứ phù hợp riêng; cần dừng tiếp thị thuộc phạm vi rút đồng ý, nhưng không mặc nhiên xóa chứng từ giao dịch phải giữ theo nghĩa vụ hợp lệ.

## 17. Lưu giữ, xóa và bảo vệ vòng đời dữ liệu

Nếu không xác định **khi nào dữ liệu không còn cần thiết**, hệ thống có xu hướng giữ mọi thứ vì “có thể hữu ích”. PbD đưa quy tắc lưu giữ vào **data model và job vận hành**, không chỉ văn bản.

| Dữ liệu | Mục đích tiêu biểu | Sự kiện/tiêu chí cần xác định | Rủi ro nếu bỏ qua |
|---|---|---|---|
| Tiến độ học | Tiếp tục học, ghi nhận kết quả. | Hoàn tất khóa, kết thúc chương trình/tài khoản theo lịch được phê duyệt. | Lưu mãi lịch sử học ngoài nhu cầu hoặc không đáp ứng được yêu cầu quyền. |
| Log chẩn đoán | Phát hiện và sửa lỗi. | Kết thúc kỳ chẩn đoán, ngoại lệ điều tra hợp lệ. | Log trở thành bản sao dữ liệu riêng tư không kiểm soát. |
| Ticket hỗ trợ | Giải quyết vấn đề của người gửi. | Đóng ticket và hết giai đoạn lưu phục vụ hỗ trợ/nghĩa vụ. | Tệp đính kèm chứa dữ liệu nhạy cảm bị giữ quá lâu. |
| Thông tin giao dịch | Thanh toán, hoàn tiền và nghĩa vụ hồ sơ. | Kết thúc thời hạn hoặc tiêu chí theo nghĩa vụ thực tế. | Xóa nhầm chứng từ phải giữ hoặc giữ quá rộng mọi dữ liệu. |
| Sự kiện tiếp thị | Gửi bản tin/lựa chọn nhận tin. | Mục đích kết thúc, rút lựa chọn và thời hạn bằng chứng hợp lệ. | Gửi tiếp nội dung sau khi người dùng rút đồng ý. |
| Dữ liệu AI/analytics | Đánh giá/huấn luyện theo mục đích cụ thể. | Hoàn tất mục đích, hết kỳ đánh giá hoặc điều kiện mới được xem xét. | Tập huấn luyện, embedding và dự đoán nằm ngoài sơ đồ xóa. |

### Một retention rule cần đủ thông tin

- **Phạm vi:** nhóm dữ liệu, mục đích, hệ thống và bên nhận.
- **Mốc bắt đầu:** tạo bản ghi, đóng ticket, kết thúc khóa hoặc sự kiện được phê duyệt.
- **Thời hạn hoặc tiêu chí:** do tổ chức xác định dựa trên nhu cầu và luật áp dụng, không dùng con số phỏng đoán.
- **Ngoại lệ:** căn cứ giữ có giới hạn, người phê duyệt và thời điểm rà soát.
- **Hành động kết thúc:** xóa/hạn chế/ẩn danh phù hợp với điều kiện xử lý.
- **Bằng chứng:** job, xác nhận của bên nhận, bản sao và tình huống khôi phục.

**Không nhầm xóa trên UI với xóa dữ liệu.** Soft delete, cache, search index, BI, file xuất, nhà cung cấp và backup phải được xem theo khả năng thực thi và nghĩa vụ áp dụng. Khi không thể xóa tức thời một bản sao lưu vì cơ chế khôi phục, cần chính sách phù hợp, giới hạn sử dụng và quy trình áp lại quyết định xử lý khi restore; không coi backup là lý do giữ mọi dữ liệu vô hạn.

## 18. Privacy by Design với AI và phân tích dữ liệu

AI tạo ra rủi ro khác dữ liệu đầu vào: **dữ liệu suy luận** có thể gắn với cá nhân, kết quả có thể sai, và bên nhận có thể sử dụng nó để ra quyết định ảnh hưởng tới người học/nhân viên.

### Kịch bản: dự đoán nguy cơ bỏ học

Nhóm Data muốn dự đoán ai có khả năng không hoàn thành khóa. Đề xuất ban đầu là dùng toàn bộ lịch sử click, tin nhắn hỗ trợ, vị trí GPS, ngày sinh, nơi làm việc và dữ liệu mua hàng.

Một quy trình PbD nên hỏi:

1. **Mục đích có đủ cụ thể không?** Ví dụ hỗ trợ học viên trước hạn khóa, khác với đánh giá hiệu suất nhân viên.
2. **Bên nhận kết quả là ai?** Học viên, tư vấn học tập hay quản lý doanh nghiệp? Mỗi nhóm có hệ quả khác.
3. **Dữ liệu nào thật sự cần?** Thử tiến độ, ngày học gần nhất và hạn khóa, so sánh phương án ít trường hơn.
4. **Đầu ra có thể gây hại thế nào?** Gán nhãn sai, đánh giá tiêu cực, phân biệt đối xử hoặc áp lực không phù hợp.
5. **Có khả năng giải thích đúng không?** Phân biệt suy luận, tương quan và nguyên nhân.
6. **Chính sách xử lý là gì?** Căn cứ, minh bạch, quyền, thời hạn, tập huấn luyện, model output, bên nhận và yêu cầu PIA/DPIA khi cần.
7. **Ai kiểm tra kết quả?** Có quy trình hiệu chỉnh dữ liệu sai và xem xét con người khi pháp luật/thiết kế yêu cầu không?

### Những kiểm soát thường hữu ích

| Giai đoạn AI | Ví dụ kiểm soát PbD |
|---|---|
| **Thu thập dữ liệu** | Chọn nguồn/đặc trưng thật sự liên quan, giảm tần suất và mức định danh khi phù hợp. |
| **Chuẩn bị tập dữ liệu** | Phân tách môi trường, hạn chế truy cập, rà soát nhóm dễ bị tổn thương và khả năng tái nhận diện. |
| **Huấn luyện/đánh giá** | Xác định mục đích, lịch giữ, kiểm thử sai lệch và sự phù hợp của dữ liệu; không sao chép ticket riêng tư mặc định. |
| **Suy luận** | Giới hạn người được nhận điểm dự đoán, mô tả độ bất định, không trình bày suy đoán như sự thật. |
| **Tích hợp nhà cung cấp** | Xác định bên nào dùng đầu vào/đầu ra cho mục đích riêng, xem hợp đồng và các điều kiện xử lý/chia sẻ. |
| **Sau triển khai** | Theo dõi lỗi, thay đổi mô hình, phản hồi của cá nhân, xóa/hạn chế dữ liệu đầu vào và đầu ra khi áp dụng. |

**Không được giả định** dữ liệu đã qua mô hình thì không còn là dữ liệu cá nhân; embeddings, nhãn phân loại, dự đoán và mã định danh có thể vẫn liên kết tới người học. Nếu tính năng đưa ra quyết định có tác động đáng kể, cần xem yêu cầu riêng về quyết định tự động và biện pháp bảo vệ theo luật áp dụng.

## 19. Privacy by Design khi mua hoặc tích hợp dịch vụ bên thứ ba

Một sản phẩm có thể tối thiểu hóa dữ liệu trong hệ thống chính nhưng gửi nguyên hồ sơ cho nhà cung cấp. Vì thế review nhà cung cấp phải diễn ra **trước tích hợp**, không chỉ lúc ký hợp đồng.

| Câu hỏi đánh giá | Vì sao quan trọng? | Ví dụ biện pháp |
|---|---|---|
| **Bên nhận cần dữ liệu nào?** | Ngăn chuyển bản sao quá rộng. | Dịch vụ gửi email chỉ nhận email đích và nội dung cần gửi. |
| **Bên nhận xử lý theo vai trò gì?** | Xác định trách nhiệm theo hoạt động thực tế. | Ghi rõ xử lý theo chỉ dẫn hay có mục đích độc lập cần đánh giá. |
| **Có nhà thầu phụ hoặc chuyển dữ liệu?** | Phát sinh nơi nhận và điều kiện xử lý mới. | Danh mục subprocessor, điều kiện chuyển và kiểm soát tương ứng khi áp dụng. |
| **Cách xóa/trả dữ liệu ra sao?** | Tránh mắc kẹt dữ liệu sau khi hết hợp đồng. | Quy trình xóa và bằng chứng, lịch giữ bản sao phù hợp. |
| **Có log/backup ngoài tầm nhìn?** | Tạo dữ liệu tồn dư khó đáp ứng quyền. | Bản đồ luồng, thời hạn, quy trình khôi phục và hạn chế sử dụng. |
| **Có dùng dữ liệu để huấn luyện hoặc quảng cáo riêng?** | Có thể là mục đích độc lập với dịch vụ thuê. | Xem điều kiện, thông báo, căn cứ và biện pháp loại trừ/tách biệt. |
| **Có hỗ trợ yêu cầu quyền hoặc sự cố?** | Cần phản hồi đúng phạm vi và thời hạn. | Hợp đồng, điểm liên hệ, workflow và kiểm thử phối hợp. |

**Hợp đồng không tự tạo căn cứ xử lý cho mọi hoạt động.** Phải xem cả mục đích, luật áp dụng, vai trò và hành vi thật của API/SDK/vendor. Một nhà cung cấp cam kết bảo mật cao vẫn có thể nhận quá nhiều trường so với mục đích.

## 20. PIA/DPIA: đánh giá tác động để thiết kế tốt hơn

**Privacy Impact Assessment (PIA)** là cách đánh giá tác động quyền riêng tư của một dự án/hoạt động. **Data Protection Impact Assessment (DPIA)** là thuật ngữ được dùng trong những khung pháp luật cụ thể, ví dụ GDPR, với điều kiện bắt buộc và nội dung riêng khi rủi ro thuộc phạm vi quy định. Không nên đồng nhất mọi buổi họp privacy review với DPIA pháp lý đã hoàn thành.

### Khi nào nên tăng mức đánh giá?

Các dấu hiệu cần xem rủi ro có thể bao gồm:

- Theo dõi hành vi quy mô hoặc tần suất lớn, liên kết dữ liệu nhiều nguồn.
- Tạo hồ sơ/dự đoán cá nhân có thể ảnh hưởng cơ hội hoặc quyền lợi.
- Xử lý nhóm dữ liệu nhạy cảm hoặc dữ liệu của trẻ em/nhóm dễ bị tổn thương.
- Chia sẻ mới cho doanh nghiệp, đối tác hoặc bên nhận có mục đích độc lập.
- Dùng công nghệ mới, kết hợp dữ liệu theo cách người dùng khó dự đoán.
- Xử lý dữ liệu lâu dài, khó xóa hoặc có nhiều bản sao và nhà cung cấp.

**Đây là chỉ dấu thảo luận**, không phải danh sách tự động xác định DPIA bắt buộc. Trường hợp thật cần đối chiếu luật, hướng dẫn có thẩm quyền và tính chất xử lý.

### Cấu trúc đánh giá thực hành

| Thành phần | Nội dung cần chứng minh |
|---|---|
| **Mô tả hoạt động** | Mục đích, dữ liệu, nguồn, chủ thể, luồng và bên nhận. |
| **Tính cần thiết và tương xứng** | Vì sao phải xử lý, đã xem phương án ít xâm phạm hơn chưa? |
| **Căn cứ, minh bạch và quyền** | Điều kiện xử lý, thông báo, lựa chọn và kênh thực hiện quyền. |
| **Rủi ro đối với cá nhân** | Tiết lộ, suy luận sai, phân biệt đối xử, giám sát ngoài kỳ vọng, mất kiểm soát. |
| **Biện pháp giảm thiểu** | Mặc định, data contract, quyền, mã hóa, tổng hợp, retention, review con người. |
| **Rủi ro còn lại và quyết định** | Owner, chấp thuận có điều kiện hoặc thay đổi thiết kế, thời điểm rà soát. |
| **Bằng chứng** | Kết quả test, cấu hình, quy trình vendor, xóa và audit phù hợp. |

Nếu đánh giá cho thấy mục đích không có căn cứ hoặc rủi ro không thể chấp nhận theo điều kiện áp dụng, không nên coi việc viết thêm disclaimer là biện pháp đầy đủ. Có thể phải **giảm phạm vi, thiết kế lại hoặc không triển khai** hoạt động.

## 21. Privacy threat modeling: đặt câu hỏi về tác động đến con người

Security threat modeling thường hỏi kẻ tấn công có thể phá bảo mật thế nào. **Privacy threat modeling** còn hỏi **hoạt động hợp lệ về mặt kỹ thuật có gây mất quyền kiểm soát hoặc tác động không mong muốn** không.

### Sáu nhóm tình huống minh họa

1. **Thu quá mức:** biểu mẫu hoặc SDK thu thêm dữ liệu không cần cho tính năng.
2. **Liên kết danh tính ngoài kỳ vọng:** dữ liệu B2B và B2C bị ghép vì cùng email.
3. **Mất ranh giới người nhận:** quản trị viên được xem hồ sơ cá nhân ngoài chương trình.
4. **Sử dụng mục đích mới:** log an toàn được chuyển sang đánh giá năng suất nhân viên.
5. **Tồn dư dữ liệu:** file xuất, tập huấn luyện hoặc backup không thuộc luồng xóa.
6. **Quyền không thực thi được:** người dùng rút đồng ý nhưng SDK hoặc hàng đợi vẫn tiếp tục xử lý.

Đối với từng tình huống, đánh giá **khả năng xảy ra, mức tác động, nhóm cá nhân bị ảnh hưởng và cách phát hiện**, theo phương pháp rủi ro được tổ chức chọn. Không đánh giá duy nhất “thiệt hại doanh nghiệp”; quyền riêng tư của cá nhân có thể bị ảnh hưởng ngay cả khi hệ thống không bị xâm nhập.

### Tạo giả thuyết kiểm thử từ rủi ro

**Giả thuyết:** báo cáo doanh nghiệp có thể làm lộ khóa tự mua khi một email dùng cho hai chương trình.  
**Kiểm thử:** tạo tài khoản thử có khóa B2C và B2B; thử quyền quản trị viên B2B ở API và bản export.  
**Kỳ vọng:** chỉ dữ liệu thuộc chương trình được cấp quyền xuất hiện.  
**Bằng chứng:** kết quả test, phiên bản API và cấu hình quyền; không đưa hồ sơ thật của người học vào báo cáo lỗi.

## 22. Vai trò của các nhóm trong Privacy by Design

PbD không phải công việc riêng của bộ phận Privacy hay một bản xét duyệt cuối sprint.

| Nhóm | Trách nhiệm thực hành | Câu hỏi nên đặt |
|---|---|---|
| **Product/Business Owner** | Xác định mục đích, trường thiết yếu, kết quả cần có và tác động người dùng. | Không có dữ liệu X, tính năng có thật sự thất bại không? |
| **UX/Content Design** | Đưa minh bạch, lựa chọn và quyền vào hành trình đúng lúc, dễ hiểu và tiếp cận được. | Người dùng có thể hiểu và từ chối một hoạt động tùy chọn khi phù hợp không? |
| **Engineering/Architecture** | Thiết kế schema, API, phân quyền, mặc định và luồng dữ liệu. | Có chỗ nào truyền/ghi dữ liệu vượt mục đích không? |
| **Data/Analytics/AI** | Giảm đặc trưng, hạn chế liên kết, quản lý dữ liệu suy luận và tập huấn luyện. | Có thể đạt kết quả bằng ít dữ liệu hoặc mức định danh thấp hơn không? |
| **Security/SRE** | Bảo vệ dữ liệu, log, môi trường, khôi phục và ứng phó sự cố. | Có kiểm soát truy cập và bằng chứng đủ nhưng không ghi dữ liệu thừa không? |
| **Privacy/Legal/DPO khi có** | Đánh giá căn cứ, minh bạch, quyền, rủi ro, PIA/DPIA và luật áp dụng. | Biện pháp và trách nhiệm có đáp ứng điều kiện xử lý thực tế không? |
| **Procurement/Vendor Management** | Đánh giá bên nhận, hợp đồng, mục đích độc lập, xóa và nhà thầu phụ. | Nhà cung cấp có cần và được phép nhận những trường này không? |
| **Support/Operations** | Thực thi quyền, xử lý sai dữ liệu và phản hồi trung thực. | Có thể sửa/xóa đúng nơi, đúng thời hạn và theo dõi phần còn chờ không? |

**Phân công không có nghĩa chia cắt trách nhiệm:** Product không thể quyết định mọi câu hỏi pháp lý, Privacy không thể tự viết kiểm soát API, Engineering không thể coi một cờ cấu hình là căn cứ pháp luật. Phải có **Owner cho hoạt động** và cơ chế phối hợp rõ ở các điểm chuyển giao.

## 23. Áp dụng PbD trong quy trình phát triển sản phẩm

Một nhóm dùng Agile có thể đưa tiêu chí vào các điểm quyết định hiện có thay vì tạo một quy trình giấy tờ song song thiếu hiệu lực.

| Thời điểm | Câu hỏi/đầu ra PbD | Điều kiện cần xem |
|---|---|---|
| **Discovery** | Mục đích, nhóm dữ liệu dự kiến, người nhận và ảnh hưởng đến cá nhân. | Có mục đích quá rộng hoặc dữ liệu không cần không? |
| **Prioritization** | Mức rủi ro và nhu cầu review chuyên sâu. | Có xử lý nhạy cảm, suy luận/AI hoặc bên nhận mới không? |
| **Design** | Dữ liệu cần, sơ đồ luồng, mặc định, UX thông báo và quyền. | Có phương án ít xâm phạm hơn nhưng vẫn đạt mục tiêu không? |
| **Architecture review** | Schema, trust boundaries, data contracts, quyền, retention. | Có bản sao không có Owner hoặc kênh xóa không rõ không? |
| **Implementation** | Kiểm soát thực thi ở frontend/backend/pipeline/SDK. | Dữ liệu gửi thực tế có khớp thiết kế không? |
| **Testing** | Test phân quyền, tối thiểu hóa, default, lựa chọn, xóa và bảo mật. | Có sai lệch hoặc lỗi cross-tenant phải chặn phát hành không? |
| **Release review** | Bằng chứng, rủi ro còn lại, quyết định và Owner. | Các yêu cầu bắt buộc và điều kiện phê duyệt đã đáp ứng chưa? |
| **Operations** | Theo dõi sự cố, quyền cá nhân, nhà cung cấp và thời hạn lưu. | Hệ thống thay đổi mà thông báo/kiểm soát chưa cập nhật không? |
| **Decommission** | Kết thúc mục đích, chuyển/xóa dữ liệu, gỡ quyền tích hợp. | Có sao lưu, bản xuất hoặc dữ liệu tại đối tác còn ngoài kế hoạch không? |

### Definition of Done có quyền riêng tư

Một user story xử lý dữ liệu cá nhân có thể được xem là sẵn sàng phát hành khi:

- Mục đích và **luật/căn cứ liên quan đã được xác minh** theo quy trình.
- Schema/payload chỉ chứa trường được phê duyệt; quyền và phạm vi tenant được kiểm thử.
- UI giải thích đúng, không gây hiểu nhầm về lựa chọn và kênh thực hiện quyền.
- Log/analytics/vendor không âm thầm tạo luồng ngoài phạm vi.
- Có retention rule và Owner, phương án xử lý khi hết hạn và yêu cầu quyền.
- Rủi ro còn lại, kiểm thử và phê duyệt được ghi nhận ở mức tương xứng.

Danh sách chỉ là **mẫu công việc**, không tự khẳng định tuân thủ mọi quy định.

## 24. Case study: thiết kế lại tính năng “nhắc học” của LearnHub

**Bối cảnh:** LearnHub cần gửi nhắc học viên khi khóa được doanh nghiệp phân công sắp đến hạn. Nhóm kinh doanh muốn tăng tỷ lệ hoàn thành; nhóm dữ liệu đề xuất theo dõi từng lần click, nhịp gõ bàn phím, địa chỉ IP, GPS và toàn bộ tương tác hỗ trợ để dự đoán rủi ro bỏ học. Nhà cung cấp email đề nghị nhận cả hồ sơ học viên.

### Bước 1 — Chốt một mục đích cụ thể

> “Gửi một lời nhắc tới người học thuộc chương trình được phân công khi hạn hoàn thành sắp tới và hệ thống chưa ghi nhận khóa đó hoàn tất.”

**Không đồng nhất** lời nhắc học với phân tích năng suất hoặc dự đoán tâm lý học viên. Nếu muốn làm các hoạt động ấy, cần mục đích, điều kiện và đánh giá mới.

### Bước 2 — Xác định dữ liệu tối thiểu

| Dữ liệu đề xuất | Đánh giá sơ bộ | Lý do |
|---|---|---|
| Mã học viên và chương trình/khóa | Cần liên kết đúng người và khóa. | Giới hạn người được nhận nhắc và phạm vi B2B. |
| Hạn khóa | Cần cho điều kiện gửi. | Xác định thời điểm nhắc. |
| Trạng thái hoàn thành | Cần. | Tránh gửi nhắc khi đã hoàn thành. |
| Địa chỉ/kênh nhận đã được phép dùng | Có thể cần theo phương thức thông báo được xác định. | Gửi đúng người qua kênh phù hợp. |
| GPS chi tiết | Chưa có lý do cần cho lời nhắc. | Không thu cho mục đích này. |
| Nhịp gõ và từng click | Quá mức nếu chỉ cần trạng thái hoàn thành. | Không kích hoạt tracking để phục vụ nhắc cơ bản. |
| Nội dung ticket hỗ trợ | Không cần cho điều kiện nhắc. | Không trộn mục đích hỗ trợ vào nhắc học. |
| Điểm dự đoán bỏ học | Chưa cần cho quy tắc đơn giản. | Đánh giá riêng nếu thật sự phát sinh mục đích phân tích. |

### Bước 3 — Thiết kế luồng và quyền

**Learning Service** tính điều kiện nhắc, **Notification Service** nhận ID thông điệp, kênh và dữ liệu cần gửi, **email provider** chỉ nhận thông tin phục vụ giao thư. Hệ thống báo cáo B2B chỉ nhận dữ liệu học thuộc chương trình và quyền được xác định. Không truyền ticket hỗ trợ hay hồ sơ B2C vào pipeline.

### Bước 4 — Mặc định và minh bạch

Người học được giải thích trong giao diện rằng nhắc học dựa trên **hạn khóa và trạng thái hoàn thành**; nội dung nhắc không nên phơi bày điểm số trên màn hình khóa điện thoại hoặc kênh không được bảo đảm. Nếu có tùy chọn riêng, thiết kế quyền lựa chọn và căn cứ xử lý chính xác theo hoạt động.

### Bước 5 — Retention và quyền

Nhật ký gửi có mục đích và thời hạn khác dữ liệu tiến độ học. Khi học viên yêu cầu truy cập, sửa tiến độ hoặc xóa trong phạm vi luật, workflow phải tra được dữ liệu ở dịch vụ gốc, log và nhà cung cấp liên quan. Nếu sự kiện đã xếp hàng, cần xử lý điều kiện gửi hiện hành khi phù hợp.

### Bước 6 — Acceptance tests

| Test | Đầu vào | Kết quả kỳ vọng |
|---|---|---|
| **PBD-01** | Người học đã hoàn tất khóa. | Không phát lời nhắc còn phụ thuộc trạng thái chưa hoàn thành. |
| **PBD-02** | Học viên có khóa B2C và B2B cùng tài khoản. | Lời nhắc/chương trình B2B không kéo dữ liệu khóa cá nhân ngoài phạm vi. |
| **PBD-03** | API nhận trường GPS/thông tin riêng tư ngoài schema. | Không dùng/ghi trường dư thừa; có kiểm soát validation. |
| **PBD-04** | Nhân viên hỗ trợ mở hồ sơ người học. | Chỉ xem trường cần cho nhiệm vụ, không phải toàn bộ dữ liệu. |
| **PBD-05** | Email provider bị lỗi hoặc sự kiện gửi trùng. | Có idempotency, retry và log có giới hạn; không lộ dữ liệu thừa. |
| **PBD-06** | Quyền truy cập B2B bị thử bằng tenant khác. | Backend từ chối truy cập và xuất dữ liệu ngoài phạm vi. |
| **PBD-07** | Người học sửa tiến độ đã ghi sai. | Workflow cập nhật và đối soát các hệ thống theo phạm vi cần thiết. |
| **PBD-08** | Hết thời hạn log nhắc theo chính sách đã phê duyệt. | Có tác vụ xóa/hạn chế tương ứng và bằng chứng kiểm tra. |

**Kết quả:** tính năng vẫn có thể nhắc người học theo mục đích, trong khi **ít dữ liệu hơn, phạm vi chia sẻ rõ hơn, hệ thống đơn giản hơn và quyền của cá nhân có đường thực thi**. Tuy nhiên, mọi lựa chọn phải được đánh giá với quy định và dữ liệu thực tế; bảng chỉ là ví dụ thiết kế.

## 25. Bảo vệ quyền riêng tư không đồng nghĩa hy sinh an toàn

Đôi lúc cần dữ liệu để bảo vệ tài khoản, phòng gian lận hoặc điều tra sự cố. **Privacy by Design không yêu cầu loại bỏ mọi log bảo mật** hoặc cấm mọi phân tích. Hãy tách **mục đích và dữ liệu tối thiểu** của hoạt động an toàn khỏi hoạt động tiếp thị hoặc giám sát nhân sự.

### Ví dụ log đăng nhập

Một hệ thống có thể cần lưu mã sự kiện, dấu thời gian, trạng thái đăng nhập, thông tin thiết bị/mạng ở mức cần thiết và mã tương quan để phát hiện truy cập bất thường. Nhưng điều đó không tự cấp quyền:

- Ghi toàn bộ nội dung mật khẩu, token hoặc request body vào log.
- Dùng log an toàn làm công cụ chấm điểm năng suất khi chưa có đánh giá riêng.
- Giữ mọi sự kiện vĩnh viễn không có tiêu chí lưu.
- Cho tất cả nhân viên xem log gắn định danh.

### Quan hệ giữa bảo mật và riêng tư

**Security** hỏi “Làm sao ngăn truy cập trái phép vào dữ liệu đang có?”. **Privacy** còn hỏi “Có nên có dữ liệu này, ai được dùng để làm gì, trong bao lâu, cá nhân có quyền nào?”. Cả hai cần phối hợp; một hệ thống có thể rất bảo mật nhưng vẫn thu thập quá mức hoặc dùng dữ liệu ngoài kỳ vọng.

## 26. Các anti-pattern phổ biến

1. **Privacy review ở ngày cuối:** thiết kế đã phụ thuộc dữ liệu thừa và bên nhận không thể thay đổi nhanh.
2. **Chỉ thêm trang privacy notice:** văn bản rõ không sửa việc API, SDK hoặc vendor xử lý ngoài phạm vi.
3. **Mã hóa mọi thứ để khỏi giảm dữ liệu:** bảo vệ tính bí mật nhưng không chứng minh tính cần thiết hoặc giới hạn mục đích.
4. **Checkbox đồng ý chung cho mọi hoạt động:** không phân tách chức năng dịch vụ, quảng cáo và chia sẻ có mục đích riêng.
5. **Trạng thái mặc định mở rộng:** hồ sơ công khai, tracking tùy chọn tự bật, export chứa mọi trường.
6. **Frontend ẩn trường, backend vẫn trả:** dữ liệu thừa đến client và có thể bị lưu.
7. **Dữ liệu B2B/B2C tự động gộp theo email:** vượt mục đích và ranh giới tenant.
8. **Log request body không lọc:** vô tình giữ thông tin xác thực hoặc dữ liệu nhạy cảm.
9. **Chỉ áp retention cho database chính:** bỏ qua warehouse, cache, file xuất và đối tác.
10. **Xóa tài khoản = xóa toàn bộ:** không kiểm tra dữ liệu phải giữ hợp lệ hoặc bản sao còn tồn tại.
11. **Văn bản hợp đồng là đủ cho vendor:** không kiểm tra payload, mục đích riêng, nhà thầu phụ và đường xóa.
12. **Có PIA/DPIA là xong:** biện pháp đề xuất chưa được triển khai hoặc kiểm thử.
13. **Đánh giá AI chỉ bằng độ chính xác:** bỏ qua dữ liệu suy luận, người nhận, tác động và sai lệch đối với cá nhân.
14. **Chỉ đo lượng dữ liệu bị lộ sau sự cố:** không đánh giá thu thập, quyền hoặc theo dõi ngoài kỳ vọng dù không có tấn công.
15. **Không có Owner:** không ai chịu trách nhiệm kiểm tra mục đích, luật, retention hoặc dữ liệu bên thứ ba.
16. **Tối ưu conversion của nút “Đồng ý”:** có thể làm lựa chọn thiếu tự nguyện và thông tin, không phản ánh chất lượng minh bạch.
17. **Tự chuyển căn cứ khi bị rút đồng ý:** đổi nhãn xử lý để vô hiệu hóa lựa chọn cá nhân mà chưa có đánh giá thực chất.
18. **Không rà soát khi sản phẩm thay đổi:** thêm SDK, feature mô hình hoặc người nhận mới nhưng dùng nguyên cấu hình và thông báo cũ.

## 27. Cách đo PbD trong vận hành

**Không đo sự thành công chỉ bằng số biểu mẫu được phê duyệt.** Hãy theo dõi **kiểm soát có hiệu lực** và các vấn đề còn tồn tại theo rủi ro.

| Chỉ số/đánh giá | Cho biết điều gì | Cảnh báo khi dùng |
|---|---|---|
| **Tỷ lệ thay đổi dữ liệu có purpose ID và Owner** | Khả năng truy vết lý do thêm trường hoặc người nhận. | Metadata có mặt không chứng minh căn cứ đã được đánh giá đầy đủ. |
| **Số trường/payload ngoài allowlist** | Chất lượng thực thi minimization ở API/event. | Không giảm tối đa bằng cách bỏ dữ liệu cần cho an toàn/chức năng. |
| **Tỷ lệ test phân quyền theo tenant và record** | Khả năng ngăn vượt quyền dữ liệu. | Chỉ đếm test chạy chưa chứng minh đã bao phủ tất cả luồng. |
| **Số SDK/vendor chưa có review** | Điểm mù về bên nhận và mục đích. | Cần đánh giá theo mức rủi ro, không chỉ tổng số tích hợp. |
| **Lỗi lệch giữa notice và hành vi** | Minh bạch có khớp hệ thống thực tế không. | Một lỗi tiết lộ nghiêm trọng có thể quan trọng hơn nhiều lỗi câu chữ nhỏ. |
| **Tỷ lệ retention job có đối soát** | Khả năng xóa/hạn chế theo lịch. | Không coi job thành công là mọi bản sao đã hết. |
| **Yêu cầu quyền còn chờ hoặc quá hạn** | Điểm nghẽn trong thực hiện quyền. | Hạn phải tính theo luật áp dụng, không dùng con số chung. |
| **Số rủi ro PIA/DPIA chưa có Owner/biện pháp** | Công việc giảm thiểu chưa được giải quyết. | Đếm số lượng không thay thế xem mức độ tác động. |
| **Kiểm thử hiểu thông báo và lựa chọn** | Người dùng biết dữ liệu dùng thế nào và hành động được không. | Tỷ lệ nhấn đồng ý cao không có nghĩa minh bạch tốt hơn. |

### Dấu hiệu trưởng thành tốt

Nhóm phát triển **tự đặt câu hỏi mục đích và dữ liệu trước khi viết code**, review schema bắt được trường thừa, thay đổi vendor có checklist, test cross-tenant chạy thường xuyên, người dùng thực hiện quyền qua kênh rõ ràng, và retention job có kết quả đối soát. Đây là dấu hiệu PbD đã đi vào vận hành, không chỉ nằm trong tài liệu.

## 28. Bài tập thực hành và gợi ý lời giải

### Câu 1 — Thu mọi trường “để sau này dùng”

**Tình huống:** form học thử yêu cầu email, số điện thoại, địa chỉ nhà, ngày sinh đầy đủ và vị trí GPS dù chỉ dùng để mở một bài miễn phí.

**Gợi ý:** Xác định mục đích thực tế, làm bảng đánh giá từng trường, loại những trường chưa có lý do cần thiết, xem cách cấp quyền trải nghiệm với ít dữ liệu hơn. Nếu có hoạt động khác, đánh giá riêng căn cứ và thông tin/lựa chọn tương ứng. Mã hóa không thay thế việc này.

### Câu 2 — API bị dư dữ liệu

**Tình huống:** trang tiếp tục học chỉ cần mã bài và trạng thái, nhưng API trả toàn bộ profile có điểm, điện thoại, ngày sinh và ghi chú hỗ trợ.

**Gợi ý:** Thiết kế DTO/response allowlist theo mục đích, kiểm tra authorization và test snapshot response. Không chỉ ẩn trường ở frontend.

### Câu 3 — Quản trị viên B2B có quá nhiều quyền

**Tình huống:** quản trị viên doanh nghiệp có thể xem cả khóa cá nhân nhân viên tự mua vì hệ thống gộp theo email.

**Gợi ý:** Tách context, tenant và chương trình; kiểm tra căn cứ/điều kiện chia sẻ, phân quyền ở backend và xuất báo cáo; thử test cross-tenant và mixed B2B/B2C.

### Câu 4 — AI suy luận ngoài mục đích

**Tình huống:** log tiến độ được thu để hiển thị bài đang học, nay đội nhân sự muốn dùng nó để đánh giá năng suất và xếp hạng nhân viên.

**Gợi ý:** Đây có thể là mục đích mới với người nhận và tác động khác. Cần đánh giá lại căn cứ, tính cần thiết, minh bạch, quyền, rủi ro và nhu cầu PIA/DPIA; không tự tái sử dụng vì dữ liệu đã tồn tại.

### Câu 5 — Không xóa dữ liệu trong kho BI

**Tình huống:** nút xóa tài khoản chỉ xóa bảng tài khoản; data warehouse và nhà cung cấp còn dữ liệu.

**Gợi ý:** Bổ sung inventory, lineage, data ownership, workflow xóa/hạn chế, điều kiện ngoại lệ và đối soát kết quả. Không tuyên bố “xóa hoàn toàn” khi chưa xác minh phạm vi.

### Câu 6 — Chỉ có DPIA nhưng chưa kiểm thử

**Tình huống:** tài liệu đánh giá tác động đề nghị không gửi dữ liệu điểm cho vendor nhưng payload thực tế vẫn bao gồm cột điểm.

**Gợi ý:** Biện pháp chưa được thực thi. Sửa data contract, schema và payload, test mạng/event và hợp đồng xử lý; theo dõi kết quả trước phát hành. Hồ sơ PIA/DPIA không thay thế kiểm soát thực tế.

### Câu 7 — Thu dữ liệu để bảo mật

**Tình huống:** đội Security muốn ghi log đăng nhập, Product cho rằng PbD bắt buộc xóa mọi dấu vết ngay.

**Gợi ý:** Không đúng. Cần xác định mục đích an toàn, căn cứ và dữ liệu thực sự cần, hạn chế nội dung log, quyền và thời hạn lưu. Privacy và Security phải phối hợp thay vì coi an toàn và riêng tư luôn đối nghịch.

### Câu 8 — Nút đồng ý hoạt động không đúng

**Tình huống:** người dùng từ chối analytics tùy chọn, nhưng SDK đã gửi sự kiện trước khi lựa chọn được ghi.

**Gợi ý:** Kiểm tra quy định áp dụng và điều kiện xử lý; khi hoạt động cần có sự đồng ý trước, phải chặn SDK tới khi có lựa chọn hợp lệ. Test network và backend, không chỉ sửa màu nút hoặc privacy notice.

## 29. Checklist trước khi phát hành một tính năng có dữ liệu cá nhân

- [ ] **Mục đích:** đã được mô tả cụ thể, có người chịu trách nhiệm, phân biệt với các mục đích khác?
- [ ] **Căn cứ và luật áp dụng:** đã được đánh giá thực chất, kể cả điều kiện riêng với nhóm dữ liệu, trẻ em, theo dõi hoặc chuyển dữ liệu?
- [ ] **Tối thiểu hóa:** mỗi trường, độ chi tiết, tần suất và số bản ghi đều có lý do cần thiết?
- [ ] **Mặc định:** khi người dùng chưa thao tác, hệ thống có hạn chế xử lý tùy chọn và chia sẻ vượt nhu cầu theo điều kiện áp dụng?
- [ ] **Kiến trúc:** đã có sơ đồ nguồn, luồng, bên nhận, bản sao và dữ liệu suy luận?
- [ ] **API/event:** request/response, log và event không chứa trường ngoài phạm vi; có data contract?
- [ ] **Phân quyền:** đã thử record-level, B2B/B2C, tenant và môi trường hỗ trợ/thử nghiệm?
- [ ] **Minh bạch:** thông báo, UI, kênh lựa chọn và đường thực hiện quyền có đúng hoạt động thực tế?
- [ ] **Đồng ý/lựa chọn khi áp dụng:** có phân tách mục đích, bằng chứng và quy trình rút đồng ý thực tế?
- [ ] **Bên thứ ba:** đã xem vai trò, dữ liệu cần, mục đích, thầu phụ, điều kiện chia sẻ và đường xóa?
- [ ] **Lưu giữ:** đã xác định mốc, thời hạn/tiêu chí, ngoại lệ, Owner và hành động khi hết hạn cho các bản sao?
- [ ] **Quyền cá nhân:** có thể tiếp nhận, xác minh, định tuyến, tìm dữ liệu và đối soát xử lý theo phạm vi luật?
- [ ] **AI/analytics:** có đánh giá dữ liệu dẫn xuất, suy luận, sai lệch, người nhận và giải thích khi liên quan?
- [ ] **Rủi ro:** đã thực hiện privacy threat modeling/PIA/DPIA khi phù hợp, có biện pháp và rủi ro còn lại được xem xét?
- [ ] **Bằng chứng:** có test, Owner và hồ sơ phê duyệt phù hợp; không chỉ checkbox “Privacy reviewed”?
- [ ] **Vòng đời:** có trigger rà soát khi đổi mục đích, trường, vendor, mô hình, luật hoặc tắt tính năng?

## 30. Tóm tắt và tư duy áp dụng

**Privacy by Design là thiết kế quyền riêng tư ngay từ đầu và duy trì đến cuối vòng đời dữ liệu**, không phải chỉ xin đồng ý, thêm câu trong thông báo hoặc mã hóa hồ sơ sau khi đã thu thập. Bảy nguyên tắc nền tảng nhấn mạnh **chủ động phòng ngừa, bảo vệ theo mặc định, tích hợp vào kiến trúc, tìm lợi ích cộng hưởng, bảo vệ toàn vòng đời, minh bạch có thể kiểm chứng và đặt người dùng ở trung tâm**.

Trong mỗi quyết định sản phẩm, hãy đi theo chuỗi: **Mục đích cụ thể → dữ liệu cần thiết → luồng và người nhận → rủi ro đối với cá nhân → kiểm soát thực thi → bằng chứng kiểm thử → vận hành và rà soát**. Nếu không thể giải thích vì sao thu một trường dữ liệu, ai cần xem, khi nào xóa và người dùng làm gì nếu muốn thực hiện quyền, thiết kế còn thiếu việc cần hoàn thiện.

**Ghi nhớ:** Thành công của PbD không nằm ở số trang chính sách hay số ticket được gắn nhãn “Privacy”, mà ở việc sản phẩm **xử lý đúng dữ liệu, đúng mục đích, đúng người, đúng thời gian và có khả năng kiểm chứng**, đồng thời vẫn cung cấp chức năng có giá trị cho người dùng.
