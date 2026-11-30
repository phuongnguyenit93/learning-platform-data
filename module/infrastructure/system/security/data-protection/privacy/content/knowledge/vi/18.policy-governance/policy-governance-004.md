# Quy trình phê duyệt mục đích mới

Trong chương **Quản trị chính sách** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, một quyết định quan trọng phải được đưa ra **trước khi tổ chức bắt đầu sử dụng dữ liệu cá nhân cho một mục đích mới**: mục đích đó có cần thiết, có phù hợp với những gì đã được xác định và thông báo trước đây, có điều kiện xử lý thích hợp, có bảo vệ quyền của cá nhân và có thể vận hành đúng phạm vi không?

Ví dụ, một nền tảng học tập thu dữ liệu tiến độ để giúp học viên xem bài đã hoàn thành và cấp chứng chỉ. Sau một thời gian, các nhóm khác muốn dùng cùng dữ liệu để **gợi ý học liệu, đo hiệu quả giảng dạy, lựa chọn ứng viên tuyển dụng hoặc cung cấp phân khúc cho đối tác tiếp thị**. Các đề xuất này không thể tự động được coi là hợp lệ chỉ vì dữ liệu đã tồn tại trong kho. Chúng có **kết quả mong muốn, người hưởng lợi, người nhận, mức tác động và kỳ vọng của học viên** rất khác nhau.

**Quy trình phê duyệt mục đích mới** là cơ chế quản trị nhằm xác định, đánh giá, quyết định và kiểm soát việc bổ sung hoặc thay đổi mục đích xử lý dữ liệu cá nhân. Nó liên kết **đề xuất nghiệp vụ** với **giới hạn mục đích, căn cứ/điều kiện xử lý, tối thiểu hóa, minh bạch, quyền của chủ thể dữ liệu, nhà cung cấp, lưu giữ/xóa, an toàn thông tin và đánh giá tác động quyền riêng tư**. Kết quả không chỉ là một chữ ký, mà là các **điều kiện có thể kiểm thử và thực thi** trong sản phẩm.

> **Nguyên tắc nền tảng:** Có dữ liệu không đồng nghĩa được tự do sử dụng dữ liệu cho bất kỳ mục đích nào. Đổi một đoạn thông báo hoặc thêm nút consent không tự làm một mục đích mới hợp lệ. Quyết định phải dựa trên **hoạt động xử lý thực tế và các điều kiện áp dụng**, sau đó được triển khai và xác minh.

**Giới hạn của bài học:** Quy định về mục đích, căn cứ xử lý, đánh giá tương thích, consent, quyền chủ thể và PIA/DPIA khác nhau tùy quốc gia, vai trò của tổ chức và hoàn cảnh. Bài này đưa ra **quy trình quản trị tham khảo**; không tự đặt điều kiện, thời hạn hay cơ sở pháp lý chung cho mọi khu vực. Những ví dụ “được phê duyệt” chỉ là minh họa về quyết định có điều kiện, không phải kết luận pháp lý cho tình huống thật.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **mục đích xử lý** là gì và vì sao mục đích mới cần được xem xét **trước khi xử lý dữ liệu thật**.
2. Phân biệt **mục đích mới**, **mở rộng mục đích**, **thay đổi phương tiện xử lý**, **thay đổi bên nhận** và **làm rõ nội dung mô tả**.
3. Xác định những thay đổi là **trigger** để rà soát: nguồn dữ liệu, dữ liệu suy diễn, AI, đối tác, thời hạn lưu, nhóm chủ thể, quyền và hệ quả.
4. Lập một **hồ sơ đề xuất mục đích mới** có vấn đề nghiệp vụ, dữ liệu cần dùng, nguồn, đối tượng, căn cứ/điều kiện cần đánh giá, luồng dữ liệu và phương án ít xâm lấn.
5. Thực hiện các bước đánh giá về **giới hạn mục đích, khả năng tương thích khi tái sử dụng dữ liệu, sự cần thiết, tính tương xứng, minh bạch và quyền của cá nhân** trong phạm vi khung pháp lý áp dụng.
6. Phân định trách nhiệm giữa **đơn vị đề xuất, chủ sở hữu dữ liệu, Product, Privacy/Legal, Security, Engineering, Data, Vendor management và cấp phê duyệt**.
7. Thiết kế một workflow có **trạng thái, điều kiện chặn, hồ sơ quyết định, phiên bản, người chịu trách nhiệm và kiểm thử sau phê duyệt**.
8. Đưa kết quả phê duyệt vào **data contract, API, SDK, warehouse, IAM, consent, retention và cơ chế thực hiện quyền**.
9. Nhận diện trường hợp phải **thu hẹp, hoãn, yêu cầu đánh giá bổ sung hoặc từ chối** đề xuất thay vì hợp thức hóa bằng tài liệu.
10. Đánh giá lại quyết định khi hoạt động thực tế thay đổi, giám sát sai lệch và bảo đảm khả năng giải trình.

## 2. Mục đích xử lý dữ liệu cá nhân là gì?

Trong quản trị quyền riêng tư, **mục đích xử lý** mô tả **vì sao một tổ chức thực hiện một hoặc nhiều thao tác đối với dữ liệu cá nhân**. Mục đích nên đủ cụ thể để người dùng, người phê duyệt và kỹ thuật hiểu kết quả nào được hướng tới và giới hạn nào áp dụng.

Ví dụ:

- Xác thực học viên để cấp quyền vào khóa học.
- Ghi nhận bài hoàn thành để hiển thị tiến độ và xét chứng chỉ.
- Gửi thông báo nghiệp vụ cần thiết về khóa mà người học tham gia.
- Hỗ trợ người dùng giải quyết lỗi tài khoản.
- Phát hiện hành vi đăng nhập có nguy cơ xâm nhập theo phạm vi bảo mật đã đánh giá.
- Phân tích mức độ hoàn thành theo khóa để cải thiện nội dung đào tạo.
- Gợi ý nội dung tiếp theo dựa trên dữ liệu học tập được xác định.

Những mô tả quá rộng như **“phục vụ kinh doanh”**, **“để tối ưu trải nghiệm”** hoặc **“có thể sử dụng dữ liệu cho mọi cải tiến về sau”** thường không đủ để giới hạn hành vi xử lý hoặc viết tiêu chí kiểm thử. Cần làm rõ **cải tiến nào, dùng dữ liệu nào, kết quả gì, người nhận nào và có tác động đến ai**.

### 2.1. Mục đích khác tính năng

Một tính năng có thể có **nhiều mục đích xử lý**: ví dụ trang học trực tuyến cần xác thực tài khoản, lưu tiến độ, ghi log bảo mật, gửi email nghiệp vụ và có thể chạy phân tích tùy chọn. Không nên gộp mọi hoạt động trong tính năng vào một mục đích không phân biệt.

Ngược lại, một mục đích có thể được thực hiện qua **nhiều hệ thống**: việc hiển thị tiến độ có thể cần frontend, API, event bus, database và báo cáo. Vì vậy hồ sơ phê duyệt mục đích phải bao trùm **luồng xử lý**, không chỉ một màn hình.

### 2.2. Mục đích khác phương tiện

**Mục đích** trả lời “vì sao”; **phương tiện** trả lời “bằng cách nào”. Chuyển cơ sở dữ liệu từ A sang B có thể không thay đổi mục đích, nhưng vẫn có thể thay đổi người nhận, khu vực xử lý, rủi ro hoặc thời hạn, do đó vẫn cần rà soát thích hợp.

Thay mục đích từ “hiển thị tiến độ học tập” thành “chấm điểm khả năng tuyển dụng” là thay đổi về kết quả và tác động, ngay cả khi dùng **cùng một database và cùng các trường**.

### 2.3. Mục đích không phải một nhãn kỹ thuật

Một giá trị purpose_id = analytics trong cấu hình không chứng minh mục đích đã hợp lệ. Cần có **mô tả nghiệp vụ, cơ sở/điều kiện được đánh giá, ràng buộc dữ liệu, phạm vi quyền, người phê duyệt, phiên bản và bằng chứng thực thi**.

## 3. Thế nào là một mục đích mới?

Một đề xuất có thể thuộc các nhóm sau:

| Loại thay đổi | Ví dụ | Điều cần rà soát |
| --- | --- | --- |
| **Mục đích mới thực chất** | Từ ghi tiến độ sang đánh giá tuyển dụng. | Mục đích, căn cứ/điều kiện, kỳ vọng, quyền, tác động và các giới hạn trước xử lý. |
| **Mở rộng mục đích** | Từ gợi ý trong khóa sang gợi ý qua nhiều dịch vụ khác nhau. | Có vượt phạm vi được đánh giá không, thêm nguồn/người nhận/hệ quả nào? |
| **Tái sử dụng dữ liệu đã thu** | Dùng event tiến độ cũ để huấn luyện mô hình dự đoán. | Khả năng tương thích, điều kiện mới, quyền, dữ liệu lịch sử và retention. |
| **Thay phương tiện kỹ thuật** | Đổi database hoặc công cụ xử lý. | Có thay nơi xử lý, bên nhận, bảo mật, bản sao, quyền hay không? |
| **Thêm nhà cung cấp** | Gửi dữ liệu cho dịch vụ AI/email mới. | Vai trò bên nhận, mục đích, dữ liệu, hợp đồng, chuyển giao và lưu giữ. |
| **Tạo dữ liệu suy diễn** | Sinh điểm “có nguy cơ bỏ học”. | Loại dữ liệu mới, tính chính xác, hậu quả, người sử dụng và quyền. |
| **Thay thời hạn/độ chi tiết** | Giữ clickstream 3 năm thay vì thống kê ngắn hạn. | Tính cần thiết, giới hạn lưu giữ và tác động. |
| **Chỉ làm rõ câu chữ** | Sửa thuật ngữ mô tả chính xác hơn một hoạt động đã được duyệt. | Xác minh thực tế và quản lý phiên bản notice; không mặc định là mục đích mới. |

**Không phân loại dựa trên số dòng code hoặc số từ trong notice**. Một thay đổi một dòng trong cấu hình SDK có thể đưa dữ liệu đến bên nhận mới; một trang mô tả được viết lại dài hơn có thể không làm thay đổi hoạt động.

### 3.1. Quy tắc khởi đầu an toàn

Khi chưa rõ đề xuất có mở rộng mục đích hay không, **mở một yêu cầu xem xét** thay vì tự mặc định “không thay đổi”. Kết luận cuối có thể là “không có mục đích mới, nhưng cần kiểm soát vendor” hoặc “không phải mở rộng, chỉ cần cập nhật notice”; vẫn nên lưu căn cứ của kết luận.

## 4. Khi nào phải kích hoạt quy trình?

Các trigger nên xuất hiện ngay trong intake, PRD, change ticket, pull request và quy trình mua sắm/tích hợp.

1. **Mục tiêu nghiệp vụ mới:** dữ liệu được dùng để ra quyết định hoặc cung cấp dịch vụ khác.
2. **Consumer mới:** nhóm nội bộ hoặc đối tác mới muốn tiếp cận dữ liệu.
3. **Nguồn mới:** nhận dữ liệu từ trường, nhà cung cấp, thiết bị hoặc hồ sơ khác.
4. **Dữ liệu mới:** bổ sung trường, tăng độ chi tiết, tần suất hoặc dữ liệu nhạy cảm.
5. **Dữ liệu suy diễn/AI:** tạo nhãn, embedding, hồ sơ, xếp hạng hoặc quyết định tự động.
6. **Kết hợp tập dữ liệu:** nối dữ liệu học với dữ liệu việc làm, tài chính, chăm sóc hoặc hành vi.
7. **Mở rộng chủ thể:** chuyển từ người học trưởng thành sang trẻ em hoặc người không trực tiếp dùng dịch vụ.
8. **Thay đổi người nhận/khu vực:** SDK, nhà cung cấp, báo cáo cho trường hay tổ chức tuyển dụng.
9. **Thay đổi retention:** lưu lâu hơn, giữ thô thay vì tổng hợp, sao lưu thêm.
10. **Thay đổi quyền/lựa chọn:** tính năng mới yêu cầu consent hoặc cơ chế phản đối khác với bản cũ.
11. **Tái sử dụng cho nghiên cứu, marketing hoặc thương mại:** khác mục đích ban đầu.
12. **Chuyển mô hình sản phẩm:** dữ liệu trước đây dùng để hỗ trợ nay dùng làm điều kiện xét cơ hội.
13. **Chương trình nghiên cứu/đánh giá hiệu suất:** có khả năng tác động tới chủ thể hoặc nhận diện lại.
14. **Kết quả đánh giá/sự cố:** phát hiện hoạt động thực tế khác với phạm vi đã được duyệt.

Không phải mọi trigger đều dẫn đến **phê duyệt mục đích mới**; nhưng cần **screening có ghi nhận** để không bỏ qua điều kiện quan trọng.

## 5. Ba câu hỏi không được đánh đồng

### 5.1. Mục đích có phù hợp về nghiệp vụ và tác động không?

Tổ chức cần xác định kết quả mong muốn, nhu cầu thực, các phương án ít xâm lấn và lợi ích/ảnh hưởng tới cá nhân. Một lợi ích kinh doanh lớn không tự chứng minh mọi cách xử lý đều cần thiết.

### 5.2. Hoạt động có điều kiện xử lý thích hợp không?

Đây là câu hỏi pháp lý và quản trị: hoạt động cụ thể có căn cứ, điều kiện, giới hạn mục đích, thông báo và quyền nào theo khung pháp lý áp dụng? **Không tự chọn consent như “lối tắt”** hoặc suy rằng đã thu dữ liệu thì có thể dùng lại.

### 5.3. Hệ thống có thể thực hiện đúng điều kiện đó không?

Một mục đích đã được đánh giá vẫn không nên được bật nếu API/SDK gửi dữ liệu dư, người nhận không đúng, consent gate không hoạt động, retention thiếu hoặc quyền của cá nhân không thể thực thi.

**Phê duyệt nghiệp vụ, kết luận pháp lý và readiness kỹ thuật là ba lớp khác nhau**. Quy trình cần liên kết chúng và ngăn việc một lớp bị hiểu nhầm là đã hoàn thành tất cả.

## 6. Chính sách và tài liệu quản trị cần có

Một tổ chức có thể đặt quy trình trong bộ chính sách bảo vệ dữ liệu và thay đổi sản phẩm. Dù tên tài liệu khác nhau, nên có:

- **Chính sách giới hạn mục đích:** định nghĩa mục đích, nguyên tắc tái sử dụng, yêu cầu xem xét.
- **Danh mục hoạt động xử lý:** mục đích, loại dữ liệu, chủ thể, bên nhận, thời hạn, owner và trạng thái.
- **Quy trình phê duyệt thay đổi:** ai đề xuất, ai đánh giá, ai có quyền quyết định, trigger và release gate.
- **Hướng dẫn minimization:** cách chứng minh từng trường/nguồn cần thiết.
- **Quy trình quản lý consent/lựa chọn và notice:** hoạt động nào liên quan, cách thông tin và thực thi.
- **Quy trình đánh giá nhà cung cấp và chia sẻ:** dữ liệu gửi, hợp đồng, nơi xử lý, người nhận phụ.
- **Chính sách retention/xóa:** mục đích giữ, lịch, ngoại lệ và các hệ thống phụ thuộc.
- **Quy trình quyền chủ thể:** tìm, truy cập, sửa, xóa, phản đối hoặc hạn chế khi áp dụng.
- **Cơ chế privacy risk assessment/PIA/DPIA:** sàng lọc, người đánh giá, biện pháp và phê duyệt rủi ro.
- **Sổ quyết định và phiên bản:** lưu lý do, điều kiện, bằng chứng và mốc rà soát lại.

Không nhất thiết tạo mười hệ thống quản trị riêng. Có thể quản lý trong một workflow tích hợp, miễn là **thông tin và trách nhiệm không bị mất**.

## 7. Ai đề xuất và ai phê duyệt?

Không để người đang muốn dùng dữ liệu **tự phê duyệt toàn bộ đề xuất** nếu cơ chế quản trị đòi hỏi kiểm tra độc lập. Đồng thời, không biến Privacy/Legal thành nhóm phải tự viết toàn bộ PRD hoặc code.

### 7.1. Các vai trò thường gặp

| Vai trò | Trách nhiệm chính trong quy trình |
| --- | --- |
| **Business sponsor/Product owner** | Mô tả nhu cầu, giá trị, đối tượng, mục đích và các phương án thay thế; chịu trách nhiệm nghiệp vụ. |
| **Data/Processing owner** | Xác nhận dữ liệu đang có, nguồn, chất lượng, mục đích hiện tại và phạm vi tái sử dụng. |
| **Privacy/Legal/DPO theo vai trò thực tế** | Đánh giá điều kiện, giới hạn mục đích, nghĩa vụ minh bạch/quyền, sàng lọc PIA/DPIA và tư vấn rủi ro. |
| **Engineering/Architecture** | Vẽ luồng, liệt kê schema, điểm enforcement, khả năng minimization, kiểm thử và điều kiện vận hành. |
| **Security** | Đánh giá phân quyền, lưu trữ, truyền dữ liệu, logging, threat model, quản trị sự cố. |
| **Data/Analytics/AI** | Giải thích feature engineering, mô hình, kết quả suy diễn, độ chính xác, thiên lệch và lineage. |
| **Vendor management/Procurement** | Rà soát bên nhận, dịch vụ phụ, hợp đồng, vùng xử lý, nghĩa vụ xóa và hỗ trợ quyền. |
| **Operations/DSAR team** | Đánh giá cách vận hành retention, truy cập, đính chính, xóa, giao tiếp với chủ thể. |
| **Người phê duyệt có thẩm quyền** | Ra quyết định được ủy quyền trên căn cứ đầy đủ; chịu trách nhiệm trong phạm vi được giao. |

**Vị trí người phê duyệt cụ thể tùy tổ chức**. DPO có thể có vai trò giám sát/tư vấn độc lập; không mặc nhiên biến DPO thành người duy nhất chịu trách nhiệm pháp lý hoặc cấp phép nghiệp vụ.

### 7.2. Ví dụ RACI rút gọn

| Công việc | Product | Data owner | Privacy/Legal | Engineering | Approver |
| --- | --- | --- | --- | --- | --- |
| Mô tả mục đích và lợi ích | **R** | C | C | C | I |
| Xác minh dữ liệu/mục đích cũ | C | **R** | C | C | I |
| Đánh giá điều kiện xử lý | C | C | **R** chuyên môn | C | A theo quy trình |
| Đánh giá minimization và giải pháp | **R** | C | C | **R** kỹ thuật | I |
| Phác họa data flow và rủi ro kỹ thuật | C | C | C | **R** | I |
| Sàng lọc PIA/DPIA | C | C | **R/C** | C | A theo quy trình |
| Phê duyệt mục đích có điều kiện | C | C | C | C | **A** |
| Thực thi điều kiện và test | C | C | C | **R** | I |
| Xác minh trước khi bật xử lý thật | **R** điều phối | C | C | **R** kỹ thuật | A theo gate |
| Rà soát sau khi mục đích đổi | **R** | **R** | C | C | A theo quy trình |

RACI trên chỉ là **mẫu phân chia công việc**, không phải sơ đồ trách nhiệm pháp lý bắt buộc. Cần bảo đảm mỗi quyết định quan trọng có **một đầu mối accountable xác định** và không có “phê duyệt bằng im lặng”.

## 8. Hồ sơ đề xuất: mục đích mới phải được mô tả ra sao?

Một yêu cầu phê duyệt nên được tạo **trước khi code thu dữ liệu thật hoặc job tái sử dụng dữ liệu cũ**. Hồ sơ không nhất thiết dài nhưng phải đủ để người đánh giá nhìn thấy **hoạt động thực tế**.

### 8.1. Trường tối thiểu của hồ sơ

| Trường | Câu hỏi |
| --- | --- |
| **Mã yêu cầu và owner** | Ai đề xuất, chịu trách nhiệm và cần quyết định khi nào? |
| **Mục đích hiện tại** | Dữ liệu đã thu/lưu để làm gì, thuộc phiên bản phê duyệt nào? |
| **Mục đích đề xuất** | Kết quả mong muốn cụ thể, người hưởng lợi và điều sẽ không làm? |
| **Chủ thể dữ liệu** | Ai chịu tác động trực tiếp/gián tiếp, có trẻ em/nhóm nhạy cảm không? |
| **Loại dữ liệu** | Nguồn, trường, độ chính xác, tần suất và dữ liệu suy diễn? |
| **Thao tác xử lý** | Thu mới, đọc lại, kết hợp, phân tích, chia sẻ, lập hồ sơ, quyết định? |
| **Hệ thống và bên nhận** | API, SDK, job, kho, log, vendor, quyền và vùng xử lý nào? |
| **Thời hạn và xóa** | Giữ bao lâu, có bản sao, backup, kết quả phái sinh không? |
| **Điều kiện xử lý** | Đánh giá căn cứ, compatibility, notice, consent/quyền nào còn chờ? |
| **Phương án ít xâm lấn** | Có thể không thu, giảm trường hoặc chỉ thống kê không? |
| **Hệ quả và rủi ro** | Có thể ảnh hưởng cá nhân thế nào; cần PIA/DPIA không? |
| **Kế hoạch kiểm thử** | Điều kiện nào chứng minh hệ thống xử lý đúng phạm vi? |
| **Quyết định và điều kiện** | Ai phê duyệt, trên phiên bản nội dung nào, điều gì chặn release? |

### 8.2. Hai loại thiếu sót khác nhau

**Thông tin chưa có:** chưa xác minh vendor nhận trường nào, chưa có retention, chưa biết độ chính xác mô hình.

**Điều kiện chưa được phê duyệt:** mục đích đã mô tả rõ nhưng đánh giá pháp lý, PIA hoặc hợp đồng vẫn đang chờ.

Không được dùng giá trị “N/A” cho cả hai mà không giải thích. **Chưa biết** khác **không áp dụng**.

## 9. Bước 1: Screening khi tiếp nhận đề xuất

Screening trả lời câu hỏi: **Đây có phải thay đổi cần đánh giá sâu về mục đích hay một thay đổi không làm đổi mục đích nhưng có các kiểm soát khác cần rà soát?**

### 9.1. Bộ câu hỏi sàng lọc

1. Dữ liệu được dùng để tạo ra **kết quả, dịch vụ hoặc quyết định mới** không?
2. Nhóm cá nhân bị tác động có mở rộng không?
3. Có thêm loại dữ liệu, nguồn, tần suất hoặc mức chi tiết không?
4. Có tạo dữ liệu suy diễn, phân loại, profiling hoặc hành động tự động không?
5. Có bên nhận hoặc phạm vi truy cập mới không?
6. Có thay đổi lý do, thời hạn hoặc vùng lưu dữ liệu không?
7. Mục đích đề xuất khác điều đã thông báo hoặc đánh giá trước đây ở điểm nào?
8. Có ảnh hưởng lựa chọn/consent, quyền và kỳ vọng của cá nhân không?
9. Có dùng dữ liệu cũ được thu trong bối cảnh khác không?
10. Có cần kiểm tra PIA/DPIA, nghĩa vụ với trẻ em hoặc dữ liệu nhạy cảm không?

### 9.2. Ba kết luận screening tham khảo

- **Không có thay đổi mục đích đáng kể được xác định:** lưu lý do, nhưng vẫn có thể cần review về bảo mật/vendor/retention/notice.
- **Có thể là thay đổi mục đích hoặc chưa rõ:** chuyển sang đánh giá mục đích đầy đủ; không kích hoạt xử lý mới trong lúc thiếu điều kiện.
- **Rõ ràng có mục đích mới:** mở hồ sơ đầy đủ, người phụ trách và các bước phê duyệt liên quan.

**Screening không thay thế kết luận chuyên môn**. Một “no” ở biểu mẫu không chứng minh an toàn nếu người điền chưa biết luồng dữ liệu.

## 10. Bước 2: Đối chiếu với mục đích và dữ liệu đã có

Trước khi đánh giá mục đích mới, cần biết **hệ thống đang xử lý gì**. Có thể tham khảo:

- Danh mục hoạt động xử lý và mục đích được ghi nhận.
- Data inventory: loại dữ liệu, chủ thể, nguồn, chủ sở hữu, lịch giữ.
- Data flow map: hệ thống, API, SDK, ETL, người nhận và khu vực xử lý.
- Phiên bản thông báo đã công bố và thông tin theo ngữ cảnh.
- Bằng chứng consent/lựa chọn khi một mục đích thực sự dựa trên đó.
- Hợp đồng/cấu hình nhà cung cấp và quyền truy cập.
- Kết quả đánh giá tác động và quyết định rủi ro trước đây.
- Dữ liệu phái sinh, bảng ánh xạ, cache, log, warehouse và backup.

### 10.1. Phân biệt dữ liệu mới và dữ liệu lịch sử

Một mục đích mới có thể áp dụng **cho dữ liệu sẽ thu sau này**, nhưng đề xuất cũng có thể muốn phân tích **dữ liệu đã thu dưới thông tin và điều kiện trước đó**. Hai trường hợp không được gộp.

Ví dụ:

- Thu dữ liệu tiến độ trong tương lai để gợi ý học liệu.
- Dùng lại mọi dữ liệu tiến độ của các khóa đã kết thúc nhiều năm trước để dự đoán khả năng tuyển dụng.

**Thời điểm, bối cảnh thu và kỳ vọng của cá nhân** có thể tạo khác biệt đáng kể trong đánh giá. Không nên dùng bản thông báo mới để mặc định hồi tố mọi mục đích.

### 10.2. Hệ thống “đã có dữ liệu” có thể chưa có hồ sơ tốt

Nếu data inventory không khớp code, cần làm rõ trước khi phê duyệt. **Không xây phê duyệt trên một sơ đồ lỗi thời** chỉ vì dự án cần tiến độ nhanh.

## 11. Bước 3: Kiểm tra giới hạn mục đích và khả năng tái sử dụng

Câu hỏi quan trọng: **mục đích được đề xuất có quan hệ thế nào với mục đích ban đầu**, và những điều kiện xử lý nào cần được xác lập?

### 11.1. Không dùng khái niệm “tương thích” một cách tự động

Một số khung pháp lý có cơ chế đánh giá **tính tương thích của mục đích sử dụng tiếp theo**; những khung khác hoặc hoạt động khác có quy định/ngoại lệ riêng. **Không tự suy rằng mọi nơi đều dùng một bài kiểm tra thống nhất** hoặc rằng một kết quả “tương thích” tự thay thế căn cứ, minh bạch và quyền.

Đội đánh giá có thể tham khảo các yếu tố có ý nghĩa:

- **Mối liên hệ giữa mục đích ban đầu và mục đích mới:** có phục vụ cùng hoạt động và kỳ vọng hợp lý không?
- **Bối cảnh thu thập:** ai đã cung cấp, trong quan hệ quyền lực hoặc phụ thuộc nào?
- **Loại dữ liệu:** thường, nhạy cảm, dữ liệu trẻ em, dữ liệu tự do/suy diễn?
- **Hậu quả với cá nhân:** chỉ hỗ trợ trải nghiệm hay ảnh hưởng quyền lợi, cơ hội, uy tín?
- **Biện pháp bảo vệ:** giảm dữ liệu, phân quyền, giới hạn người nhận, kỹ thuật và hợp đồng.
- **Nguồn và thời gian:** dữ liệu đã thu từ nhiều năm trước có đúng với phạm vi dự kiến?
- **Thông báo và lựa chọn ban đầu:** cá nhân đã được nói gì và có quyền gì?

### 11.2. Ví dụ tương phản

**Bối cảnh A:** dùng trạng thái hoàn thành trong khóa để hiển thị bài tiếp theo cho chính học viên. Mục đích và tác động có thể gần với việc phục vụ khóa học, nhưng vẫn cần đánh giá cụ thể về dữ liệu, cách gợi ý, căn cứ và quyền.

**Bối cảnh B:** dùng trạng thái hoàn thành để đánh giá ứng viên và gửi điểm suy diễn cho doanh nghiệp tuyển dụng. Mục đích, người nhận và hậu quả khác đáng kể; **không được dựa vào sự tồn tại của dữ liệu** để giả định hợp lệ.

**Bối cảnh C:** dùng thống kê nhóm đã giảm nhận diện để cải thiện nội dung khóa học. Đây có thể ít xâm lấn hơn phân tích từng cá nhân, nhưng vẫn cần kiểm tra khả năng nhận diện lại, mục đích, nguồn và điều kiện xử lý.

### 11.3. Kết luận đánh giá cần viết rõ

Một ghi nhận như “compatible = true” không đủ. Nên lưu **phạm vi dữ liệu, lý do, giả định, rủi ro, điều kiện áp dụng và người phê duyệt**. Nếu còn bất định, ghi “cần thêm thông tin/điều kiện” thay vì tuyên bố kết luận.

## 12. Bước 4: Đánh giá sự cần thiết và tính tương xứng

Ngay cả khi mục đích có giá trị, cần hỏi: **cần những dữ liệu nào và có cách nào ít tác động hơn?**

### 12.1. Phân tích theo từng trường

| Trường hoặc nhóm | Mục đích dự kiến | Câu hỏi cần xem | Phương án giảm |
| --- | --- | --- | --- |
| Mã học viên nội bộ | Gắn tiến độ đúng tài khoản. | Có cần gửi ra ngoài hay chỉ trong dịch vụ? | ID có phạm vi hoặc tính toán cục bộ. |
| Bài đã hoàn thành | Gợi ý nội dung liên quan. | Cần từng sự kiện hay chỉ danh sách bài? | Dữ liệu tổng hợp trong khóa. |
| Timestamp từng click | Dự đoán hứng thú học tập. | Có thật tăng ích lợi so với tiến độ? | Giảm tần suất, chỉ event quan trọng. |
| Độ tuổi chính xác | Xây gợi ý nhóm tuổi. | Cần ngày sinh hay dải tuổi? | Nhóm tuổi nếu đủ dùng. |
| Điểm thi | Đề xuất hỗ trợ. | Có tạo quyết định hoặc gắn nhãn bất lợi? | Giới hạn phạm vi, thử phương án tự chọn. |
| Địa chỉ email | Gửi bản tin tùy chọn. | Có cần đi qua hệ thống phân tích không? | Giữ ở dịch vụ gửi và tách ID phân tích. |
| Dữ liệu vị trí | Nhắc lịch học. | Lịch học có thật cần vị trí GPS không? | Dựa trên múi giờ/giờ người dùng đặt. |
| Nhãn dự đoán | Gợi ý hỗ trợ. | Độ tin cậy, người nhận và hệ quả? | Chỉ đề xuất tại thời điểm cần, không giữ lâu. |

Không tự biến bảng minh họa thành danh sách trường được phê duyệt. **Phải có bằng chứng nhu cầu của chính mục đích được đề xuất**.

### 12.2. Sáu chiều minimization

1. **Loại dữ liệu:** trường nào có thể bỏ?
2. **Độ chính xác:** cần tới giây, mét hay dải tổng hợp?
3. **Tần suất:** có phải từng sự kiện hay chỉ một lần mỗi giai đoạn?
4. **Số chủ thể:** cần tất cả người dùng hay chỉ người tham gia tính năng?
5. **Người nhận và bản sao:** ai thật sự cần trường cụ thể?
6. **Thời hạn:** dữ liệu thô/suy diễn cần tồn tại bao lâu?

### 12.3. So sánh ít nhất một phương án không thu hoặc thu ít hơn

Quy trình phê duyệt tốt yêu cầu đề xuất nêu **phương án ít xâm lấn** và lý do chấp nhận/không chấp nhận. Nếu mục đích đạt được bằng thống kê nhóm, cần giải thích vì sao vẫn cần hồ sơ cá nhân chi tiết, nếu thực sự cần.

### 12.4. Không dùng bảo mật thay cho minimization

Mã hóa dữ liệu quá mức không biến việc thu thập thành cần thiết. **Bảo mật tốt là điều kiện hỗ trợ**, không thay thế đánh giá nên thu và dùng dữ liệu nào.

## 13. Bước 5: Đánh giá căn cứ và điều kiện xử lý

Ở bước này, người có trách nhiệm Privacy/Legal và chủ sở hữu nghiệp vụ cần xác định **căn cứ/điều kiện nào áp dụng cho từng hoạt động xử lý và liệu đề xuất có được tiếp tục**.

### 13.1. Phân biệt mục đích với căn cứ

Mục đích: “Gửi thông báo khóa học mà học viên đã đăng ký”.

Căn cứ/điều kiện: lý do pháp lý cho phép xử lý và các yêu cầu liên quan, được đánh giá theo khung áp dụng.

Hai việc không đồng nhất. Một mục đích nghe hợp lý **không tự làm rõ căn cứ**, và một căn cứ được viện dẫn cũng **không tự cho phép mọi loại dữ liệu hay mọi người nhận**.

### 13.2. Không mặc định consent là câu trả lời

Trong những hoàn cảnh phù hợp, consent có thể là một căn cứ xử lý; trong hoàn cảnh khác có thể có các căn cứ khác hoặc điều kiện bổ sung. Việc đánh giá phải xem:

- Consent có phải lựa chọn phù hợp và có thể được đưa ra tự nguyện theo điều kiện áp dụng không?
- Phạm vi có cụ thể, minh bạch và có khả năng ghi nhận/thu hồi khi cần không?
- Nếu có quan hệ phụ thuộc như học viên–trường học hoặc nhân viên–người sử dụng lao động, có cần xem xét đặc biệt về tính tự nguyện không?
- Nếu mục đích dựa trên căn cứ khác, có quyền phản đối, hạn chế, thông tin hoặc điều kiện khác cần triển khai không?
- Có trẻ em/người đại diện hoặc dữ liệu nhạy cảm làm phát sinh điều kiện riêng không?

**Đăng notice mới hoặc thiết kế modal không tự là bằng chứng consent hợp lệ**. Một quyết định đồng ý cho bản tin không tự mở rộng sang chia sẻ tiến độ cho nhà tuyển dụng.

### 13.3. Ghi rõ những gì chưa được xác nhận

Không tự điền “legitimate interest”, “consent” hoặc một thuật ngữ pháp lý khác vì tiện code nếu chưa có đánh giá. Có thể ghi **pending_legal_basis_review** và chặn hoạt động liên quan đến khi có kết luận được phê duyệt.

## 14. Bước 6: Quyền của chủ thể và thông báo minh bạch

Mục đích mới có thể thay đổi **điều người dùng cần biết và các quyền có thể thực hiện**.

### 14.1. Cập nhật những thông tin cần xem xét

- Ai chịu trách nhiệm và xử lý dữ liệu.
- Loại dữ liệu, nguồn trực tiếp/gián tiếp và dữ liệu suy diễn.
- Mục đích mới, điều kiện/căn cứ được đánh giá.
- Nhóm người nhận, nhà cung cấp và chuyển giao có liên quan.
- Thời hạn/tiêu chí lưu giữ, các bản sao quan trọng.
- Quyền và lựa chọn theo luật áp dụng.
- Hệ quả đáng kể của lập hồ sơ hoặc quyết định tự động khi liên quan.
- Điểm liên hệ và cách gửi yêu cầu.
- Phiên bản thông báo, thời điểm công bố và phạm vi áp dụng.

### 14.2. Công bố khác đáp ứng điều kiện xử lý

Ba việc tách biệt:

1. Nội dung notice được **phê duyệt và công bố**.
2. Người dùng **được truyền đạt thông tin thích hợp**, ở thời điểm/kênh pháp luật và bối cảnh yêu cầu.
3. Hoạt động mới **được phép bắt đầu** sau khi điều kiện và kiểm soát tương ứng đã hoàn tất.

Không nên coi ngày “có hiệu lực” trên trang là giấy phép thực thi mọi pipeline mới.

### 14.3. Tác động tới yêu cầu quyền

Nếu có dữ liệu suy diễn hoặc người nhận mới, hệ thống cần hỗ trợ tìm và xử lý dữ liệu liên quan khi quyền truy cập, đính chính, xóa, hạn chế, phản đối hoặc quyền khác áp dụng.

Ví dụ, khi sửa tiến độ nguồn, điểm dự đoán được tạo từ trạng thái cũ có thể cần được tính lại hoặc vô hiệu hóa theo chính sách. Không thể chỉ sửa một dòng database và coi đã giải quyết mọi hệ quả.

### 14.4. Người cũ và dữ liệu trước đây

Cần xác định người dùng hiện tại, người đã rời dịch vụ và dữ liệu lịch sử có bị tác động không. **Thông báo cho người mới không tự thay thế những điều kiện đối với dữ liệu người cũ**.

## 15. Bước 7: Đánh giá tác động quyền riêng tư và rủi ro

Các rủi ro cần được mô tả từ **góc nhìn cá nhân bị tác động**, không chỉ rủi ro tài chính cho tổ chức.

### 15.1. Những nguy cơ có thể xuất hiện

- Thu quá mức hoặc theo dõi thường xuyên hơn nhu cầu.
- Dùng dữ liệu trái kỳ vọng hoặc ngoài mục đích ban đầu.
- Gắn nhãn sai người, hồ sơ suy diễn không đáng tin.
- Giảm cơ hội học tập/việc làm hoặc gây phân biệt đối xử.
- Tiết lộ dữ liệu cho giảng viên, bộ phận nội bộ hoặc đối tác không có nhu cầu.
- Tái nhận diện từ dữ liệu tưởng là tổng hợp/ẩn danh.
- Không thể thực hiện quyền vì dữ liệu đã phân tán.
- Lưu lâu hơn và tăng khả năng rủi ro theo thời gian.
- Trẻ em hoặc người dễ chịu tổn hại bị tác động mạnh hơn.
- Nhà cung cấp dùng dữ liệu theo cách chưa được đánh giá.

### 15.2. PIA/DPIA được sàng lọc ở giai đoạn nào?

**Từ khi đề xuất**, không phải chờ đến sát release. Nếu hoạt động có quy mô, loại dữ liệu hoặc rủi ro đáng kể, có thể cần Privacy Impact Assessment (PIA) hoặc Data Protection Impact Assessment (DPIA) theo chương trình quản trị hoặc nghĩa vụ pháp lý áp dụng.

Những đặc điểm cần xem xét:

- Lập hồ sơ hoặc chấm điểm có hệ quả đáng kể.
- Quyết định tự động, nhất là ảnh hưởng quyền lợi.
- Dữ liệu nhạy cảm, trẻ em hoặc nhóm dễ chịu tác động.
- Theo dõi liên tục, kết hợp nhiều tập dữ liệu hoặc nhận diện lại.
- Chia sẻ rộng, xuyên khu vực hoặc tích hợp vendor mới.
- Khó giải thích, sửa, hạn chế hoặc xóa kết quả.

**Không có danh sách hay ngưỡng duy nhất** trong bài này quyết định PIA/DPIA bắt buộc cho mọi hệ thống. Phải áp dụng quy tắc của tổ chức và luật liên quan.

### 15.3. Rủi ro ban đầu và rủi ro còn lại

- **Rủi ro ban đầu:** nguy cơ trước khi tính các biện pháp dự kiến.
- **Biện pháp giảm:** tránh thu, giảm chi tiết, phân quyền, giới hạn người nhận, retention, test, thông tin và quyền.
- **Rủi ro còn lại:** nguy cơ sau khi biện pháp đã được triển khai và **có bằng chứng hoạt động**.

Không hạ điểm rủi ro chỉ vì một task có tên “Implement privacy controls” đã được tạo nhưng chưa chạy test.

## 16. Bước 8: Kiểm tra người nhận, nhà cung cấp và chuyển giao

Mục đích mới thường đồng thời tạo **dòng dữ liệu mới** đến bên nhận hoặc khu vực xử lý khác.

### 16.1. Câu hỏi cần trả lời

1. Bên nhận là bộ phận nội bộ, nhà cung cấp dịch vụ hay một tổ chức xử lý cho mục đích của họ?
2. Những trường và dữ liệu suy diễn nào thực sự được chuyển?
3. Mục đích và quyền sử dụng dữ liệu của bên nhận đã được giới hạn chưa?
4. Có bên xử lý phụ hoặc SDK gửi tự động các trường khác không?
5. Dữ liệu được lưu/chuyển qua hệ thống hoặc vùng địa lý nào?
6. Bên nhận giữ bao lâu, có thể xóa/hạn chế và hỗ trợ yêu cầu quyền không?
7. Có bản xuất, log hoặc hoạt động huấn luyện mô hình phụ trợ không?
8. Hợp đồng, kiểm soát kỹ thuật và điều kiện theo luật áp dụng đã được đánh giá chưa?

### 16.2. Đối tác không tự mang theo “giấy phép” mục đích

Một vendor có chứng chỉ bảo mật hoặc tài liệu “privacy-friendly” không chứng minh tổ chức được phép gửi toàn bộ dữ liệu cho mục đích mới. Cần **đánh giá vai trò và luồng thật**.

### 16.3. Giới hạn trường tại nguồn

Lọc dữ liệu **sau khi** vendor đã nhận không đảo ngược việc chuyển trước đó. Technical approval cần gắn data contract và khả năng chứng minh payload chỉ có trường được phép tại điểm gửi.

## 17. Bước 9: Kiểm tra retention, xóa và khả năng khôi phục

Mục đích mới có thể làm tăng thời gian lưu giữ hoặc tạo bản sao mới. Đừng ghi “dùng dữ liệu hiện có” rồi bỏ qua vòng đời.

### 17.1. Bảng theo từng loại dữ liệu

| Loại | Cần quyết định |
| --- | --- |
| Dữ liệu gốc | Có được dùng lại không, trong phạm vi nào, giữ theo lịch nào? |
| Sự kiện mới | Có cần log từng bước hay chỉ kết quả? |
| Dữ liệu tính toán/suy diễn | Tạo khi nào, cập nhật ra sao, giữ đến lúc nào? |
| Warehouse và data mart | Bản sao nào mới được tạo, ai xem, lịch xóa? |
| Cache và index | TTL, điều kiện vô hiệu, khôi phục sau xóa? |
| Log và trace | Có chứa payload cá nhân; ai có quyền; retention? |
| Backup | Có nguy cơ phục hồi dữ liệu đã xóa hoặc trạng thái consent cũ không? |
| Bản xuất và vendor | Ai chịu trách nhiệm thu hồi/xóa/hạn chế khi cần? |
| Hồ sơ phê duyệt | Bằng chứng nào cần giữ và phân quyền ra sao? |

### 17.2. Không tự ấn định thời hạn

Không dùng mặc định “90 ngày” hay “3 năm” như một yêu cầu pháp lý phổ quát. Cần xác định thời hạn/tiêu chí từ mục đích, nhu cầu và nghĩa vụ phù hợp. Developer triển khai **chính sách đã phê duyệt** và báo rõ nơi chưa thể xóa theo thiết kế.

### 17.3. Dữ liệu cũ có thể tiếp tục tồn tại cho mục đích cũ

Nếu mục đích mới bị từ chối, điều đó không tự có nghĩa mọi dữ liệu gốc phải xóa. Phải tách **từng mục đích, căn cứ/điều kiện và lịch giữ**. Ngược lại, không được giữ dữ liệu chỉ vì một mục đích mới đang “đề xuất” mà chưa có quyết định.

## 18. Bước 10: Điều kiện kỹ thuật và Privacy by Design

Một quyết định phê duyệt mục đích phải có khả năng chuyển thành **ràng buộc thực thi**.

### 18.1. Những điểm kiểm soát

- **Frontend:** thông tin và lựa chọn đúng thời điểm, dữ liệu biểu mẫu tối thiểu.
- **API:** xác thực, quyền, schema, source/subject ID và kiểm soát trường.
- **SDK:** cấu hình, điểm khởi tạo, danh mục event, bên nhận và trạng thái lựa chọn.
- **Event bus/queue:** consumer allowlist, TTL, replay và xử lý thông điệp tồn đọng.
- **ETL/warehouse:** luồng dữ liệu, phân tách mục đích, trường phái sinh, giới hạn truy vấn.
- **AI pipeline:** đầu vào, output, nguồn, độ tin cậy, người dùng kết quả và điều kiện chạy.
- **IAM/authorization:** quyền theo vai trò, chủ thể, tài nguyên và mục đích.
- **Retention/deletion:** TTL, batch job, bản sao, backup và đường xử lý yêu cầu.
- **Monitoring/logging:** phát hiện drift mà không tạo dữ liệu thừa.
- **Vendor/exports:** giới hạn payload và kiểm tra người nhận.

### 18.2. Khi thiếu điều kiện phải có gate

Không được bật chức năng xử lý dữ liệu thật chỉ vì code đã merge hoặc một phần tài liệu đã ký. Các bước như chạy thử với dữ liệu giả, chuẩn bị UI hoặc cấu hình feature flag có thể diễn ra trong phạm vi được phép, nhưng **điểm kích hoạt xử lý thật phải chờ đủ điều kiện**.

### 18.3. Quyết định phải gắn với phiên bản

Một mục đích có thể được duyệt với các điều kiện: “chỉ cho học viên hiện tại, dữ liệu tiến độ trong khóa, không chuyển bên ngoài, retention theo lịch X”. Khi developer bổ sung vendor hoặc dữ liệu lịch sử, đó là **thay đổi cần đánh giá lại**, không tự nằm trong chữ “approved”.

## 19. Quy trình end-to-end từ đề xuất đến vận hành

Một workflow tham khảo gồm mười bước. Tổ chức có thể gộp một số bước nhưng nên giữ rõ **các điểm quyết định**.

### Bước 1 — Khởi tạo yêu cầu

Business/Product nêu mục đích, giá trị, phạm vi, owner, phiên bản và thời điểm dự kiến. Nếu yêu cầu chỉ là thay công nghệ, vẫn gửi screening về thay đổi dữ liệu và người nhận.

### Bước 2 — Screening

Xác định mục đích mới/mở rộng hay chỉ thay phương tiện; kiểm tra trigger đánh giá pháp lý, Privacy Risk/PIA và nhà cung cấp.

### Bước 3 — Xác minh thực tế dữ liệu

Data owner/Engineering xác định dữ liệu hiện có, nguồn, người nhận, thời hạn, bản thông báo và lịch sử lựa chọn. Nếu data map chưa đúng, cần bổ sung trước.

### Bước 4 — Xem giới hạn mục đích và căn cứ

Privacy/Legal cùng chủ sở hữu nghiệp vụ đánh giá tính phù hợp, khả năng tái sử dụng, điều kiện áp dụng, tác động đến nhóm chủ thể và những nội dung chưa được quyết định.

### Bước 5 — Minimization và phương án

So sánh không xử lý, tổng hợp, giảm độ chi tiết, giới hạn chủ thể/người nhận hoặc các phương án khác. Ghi lý do chọn và từ chối các phương án.

### Bước 6 — Rủi ro và kiểm soát

Đánh giá hệ quả, PIA/DPIA khi cần, quyền, minh bạch, vendor, retention và an toàn thông tin; phân công người chịu trách nhiệm cho biện pháp.

### Bước 7 — Quyết định quản trị

Người có thẩm quyền quyết định **phê duyệt có điều kiện, yêu cầu sửa, hoãn hoặc từ chối**; ghi lý do và điều kiện chặn. Không dùng phê duyệt mơ hồ không chỉ rõ phạm vi.

### Bước 8 — Triển khai và cập nhật tài liệu

Engineering/Data/UX triển khai đúng trường, quyền, SDK, notice, lựa chọn và retention; cập nhật data inventory, policy, flow map, các bản hợp đồng/đánh giá khi liên quan.

### Bước 9 — Kiểm thử readiness và bật đúng phạm vi

Kiểm tra dữ liệu thật được xử lý đúng điều kiện, kể cả lỗi mạng, retry, người dùng cũ, rút consent, bản dịch, cache, job nền và bên nhận. Chỉ bật khi các điều kiện cần đã đáp ứng.

### Bước 10 — Theo dõi và rà soát thay đổi

Giám sát luồng thực tế, rủi ro, sai lệch mục đích và các mục đích phát sinh; rà soát khi trường, người nhận, mô hình, phạm vi hoặc luật áp dụng thay đổi.

~~~mermaid
flowchart TD
    A["Đề xuất mục đích hoặc tái sử dụng dữ liệu"] --> B["Screening: có mục đích mới, rủi ro hoặc người nhận mới?"]
    B --> C["Xác minh mục đích cũ, nguồn và data flow"]
    C --> D["Đánh giá điều kiện, giới hạn mục đích và quyền"]
    D --> E["Minimization, phương án thay thế, rủi ro/PIA khi cần"]
    E --> F{"Đủ cơ sở và điều kiện để quyết định?"}
    F -- "Chưa" --> G["Yêu cầu làm rõ, thu hẹp hoặc đánh giá bổ sung"]
    G --> C
    F -- "Có" --> H{"Cấp có thẩm quyền quyết định"}
    H -- "Từ chối" --> X["Không sử dụng dữ liệu cho mục đích đề xuất"]
    H -- "Sửa hoặc hoãn" --> G
    H -- "Phê duyệt có điều kiện" --> I["Ghi decision record, điều kiện và owner"]
    I --> J["Triển khai data contract, notice, quyền và retention"]
    J --> K{"Kiểm thử release gate đạt?"}
    K -- "Không" --> L["Giữ chức năng chưa kích hoạt; khắc phục"]
    L --> J
    K -- "Đạt" --> M["Bật xử lý đúng phạm vi"]
    M --> N["Giám sát, kiểm tra drift và rà soát thay đổi"]
~~~

Sơ đồ diễn tả **cơ chế quản trị**, không tự quyết định tính hợp pháp của một hoạt động cụ thể.

## 20. Những trạng thái workflow nên phân biệt

| Trạng thái | Ý nghĩa | Có được chạy mục đích mới trên dữ liệu thật? |
| --- | --- | --- |
| **Draft** | Hồ sơ đang được soạn. | Không vì trạng thái này. |
| **Submitted** | Đã gửi yêu cầu và xác định owner. | Chưa. |
| **NeedsInformation** | Thiếu dữ liệu, mục đích hoặc đánh giá. | Chưa. |
| **UnderReview** | Các nhóm đang đánh giá. | Chưa. |
| **ConditionallyApproved** | Đồng ý về phạm vi có điều kiện cụ thể. | **Chỉ khi tất cả điều kiện trước xử lý đã được kiểm chứng**; trạng thái đơn lẻ chưa đủ. |
| **ApprovedReady** | Có quyết định và bằng chứng readiness đủ theo quy trình. | Có thể triển khai đúng phạm vi được phép. |
| **Active** | Đang xử lý theo phiên bản đã chốt. | Theo điều kiện hiện hành, có giám sát. |
| **ChangesRequested** | Cần sửa đề xuất. | Không bật theo đề xuất chưa đạt. |
| **Deferred** | Hoãn vì điều kiện/thời điểm. | Không bật theo đề xuất chưa đủ. |
| **Rejected** | Không được chấp thuận. | Không xử lý theo mục đích bị từ chối. |
| **Suspended** | Tạm dừng mục đích đang hoạt động do điều kiện/rủi ro. | Tuân thủ quyết định hạn chế/tạm dừng. |
| **Retired** | Mục đích chấm dứt; xử lý vòng đời dữ liệu còn lại. | Không tiếp tục mục đích như đang hoạt động. |

Trạng thái quản trị chỉ có giá trị khi **hệ thống thực thi đúng**. Một ô “Approved” trên dashboard không tự cấp phép cho service chạy mọi loại dữ liệu.

## 21. Mẫu hồ sơ đề xuất mục đích mới

~~~yaml
new_purpose_request:
  request_id: PUR-EXAMPLE-004
  status: submitted_for_screening
  version: 1
  proposer:
    role: learning_product_owner
    accountable_business_owner: assigned_role
  current_processing:
    purpose_id: display_course_progress
    data_inventory_ref: current_inventory_to_verify
    notice_version_ref: current_notice_to_verify
    historical_data_in_scope: false
  proposed_processing:
    purpose_id: optional_course_recommendations
    description: "Gợi ý bài học tiếp theo từ tiến độ khóa hiện tại"
    intended_benefit: "Giúp học viên tiếp tục nội dung liên quan"
    prohibited_secondary_uses:
      - employment_screening
      - advertising_partner_profiles
    subjects:
      - learner
    data_sources:
      - current_course_progress
      - lesson_topic_catalog
    proposed_fields:
      - learner_scoped_reference
      - current_course_id
      - completed_lesson_ids
    inferred_outputs:
      - recommended_lesson_ids
    external_recipients: []
    processing_scope:
      product: learning_platform
      audience: enrolled_learners
      geographic_scope: requires_confirmation
  privacy_review:
    purpose_relation_review: pending
    applicable_basis_and_conditions: pending
    minimization_alternatives: to_be_documented
    transparency_and_choice: pending
    rights_and_deletion: pending
    pia_dpia_screening: pending
    residual_risk: pending
  technical_requirements:
    data_contract_ref: pending
    access_control_tests: required
    no_unapproved_field_tests: required
    job_and_retry_tests: required
    derived_data_retention_ref: pending
    vendor_flow_validation: required_if_added
  decision:
    authority: assigned_approver
    outcome: not_decided
    conditions: []
    decision_at: null
  release_gate:
    processing_activation_allowed: false
    evidence_refs: []
  review_triggers:
    - new_data_field
    - historical_data_reuse
    - new_external_recipient
    - new_model_output
    - expanded_purpose
    - changed_retention
~~~

**Đây là YAML minh họa, không phải hồ sơ đã phê duyệt.** Giá trị pending, to_be_documented và false phải được xử lý hoặc giữ như blocker theo quy trình. Không dùng chuỗi “purpose_id” như phép hợp pháp hóa tự động.

## 22. Sổ quyết định phê duyệt (decision record)

Hồ sơ đề xuất và quyết định là hai đối tượng liên quan nhưng khác nhau.

### 22.1. Quyết định cần ghi gì?

- Mã yêu cầu, mã phiên bản và nội dung đề xuất đã được xem.
- Chủ thể dữ liệu, mục đích, loại dữ liệu, nguồn, người nhận, thời hạn và phạm vi.
- Các đánh giá tương thích/căn cứ/điều kiện, lựa chọn thay thế và rủi ro.
- Kết luận: **phê duyệt có điều kiện / phê duyệt theo phạm vi được xác định / yêu cầu sửa / hoãn / từ chối**.
- Lý do chính, giả định và rủi ro còn lại.
- Những điều kiện **trước khi bật xử lý thật**, cùng owner và bằng chứng xác minh.
- Người/cấp phê duyệt có thẩm quyền, thời gian và phiên bản nội dung.
- Mốc rà soát, trigger thay đổi và điều kiện dừng/thu hồi.
- Các tài liệu liên kết: PIA/DPIA, vendor review, data inventory, notice, test evidence.

### 22.2. Tránh “phê duyệt chung mọi cách sử dụng”

Một quyết định viết “cho phép dùng dữ liệu học tập cho AI” là quá rộng nếu không nêu:

- AI để làm gì, với nhóm chủ thể nào?
- Dùng dữ liệu nguồn hay dữ liệu suy diễn nào?
- AI chỉ gợi ý hay ảnh hưởng quyết định quan trọng?
- Dữ liệu gửi ra ngoài hay xử lý nội bộ?
- Ai được xem kết quả và giữ bao lâu?
- Nếu mở rộng model hoặc vendor thì cần review lại lúc nào?

**Phạm vi là một phần của quyết định**. Vượt phạm vi phải có đường đánh giá thay đổi.

### 22.3. Phê duyệt không có nghĩa thực thi đã đạt

Decision record có thể nói “được phê duyệt với điều kiện dữ liệu không rời nền tảng”. Nếu SDK vẫn gửi request tới bên ngoài, **release gate không đạt** dù người phê duyệt đã ký.

## 23. Mã giả cho cơ chế gate trước triển khai

Một chính sách kỹ thuật có thể liên kết purpose_id với những điều kiện đã được phê duyệt. Mã giả:

~~~text
function canActivateProcessing(purposeRequest, deployment):
    decision = loadApprovedDecision(purposeRequest.id)

    if decision is missing or decision.outcome not approved:
        return BLOCK_ACTIVATION

    if deployment.purposeVersion != decision.approvedVersion:
        return REQUIRES_CHANGE_REVIEW

    if not allRequiredConditionsVerified(decision, deployment):
        return BLOCK_ACTIVATION

    if not dataContractMatchesApprovedFields(deployment):
        return BLOCK_ACTIVATION

    if not recipientsMatchApprovedScope(deployment):
        return BLOCK_ACTIVATION

    if not noticeAndUserRightsControlsReady(deployment):
        return BLOCK_ACTIVATION

    if not retentionAndDeletionControlsReady(deployment):
        return BLOCK_ACTIVATION

    if not applicableConsentOrChoiceEnforcementReady(deployment):
        return BLOCK_ACTIVATION

    return ACTIVATE_ONLY_APPROVED_SCOPE
~~~

Mã giả **không được dùng như máy quyết định pháp lý**. Các hàm conditionsVerified phải dựa trên hồ sơ có người phê duyệt và kiểm thử hệ thống thật; không cho client hoặc deploy script tự đặt approved = true.

### 23.1. Cần điều kiện kiểm soát cả batch và dữ liệu đã có

Không chỉ ngăn frontend mới. Một ETL có thể đã lên lịch xử lý dữ liệu lịch sử; một job AI có thể chạy độc lập. Release gate phải bao trùm **luồng thực tế có thể khởi chạy**, bao gồm backfill, retry, job, vendor và các phiên bản ứng dụng cũ nếu có.

## 24. Trường hợp bị từ chối hoặc phải sửa đề xuất

Quy trình hiệu quả không mặc định mọi đề xuất đều kết thúc bằng “approved”.

### 24.1. Những lý do cần dừng hoặc thu hẹp

- Mục đích không cụ thể hoặc không chứng minh được nhu cầu.
- Dữ liệu quá mức và có phương án ít xâm lấn hơn đủ dùng.
- Không xác lập được điều kiện xử lý phù hợp theo quy định áp dụng.
- Người dùng không được thông tin hoặc lựa chọn cần thiết chưa thể thực hiện.
- Mô hình có tác động đáng kể nhưng chưa kiểm chứng độ tin cậy/quyền xem xét.
- Dữ liệu trẻ em hoặc nhạy cảm có rủi ro chưa giải quyết.
- Vendor nhận hoặc dùng dữ liệu ngoài phạm vi có thể kiểm soát.
- Không thể thực hiện quyền, retention hoặc xóa theo điều kiện áp dụng.
- Có dấu hiệu sử dụng dữ liệu ban đầu cho hoạt động hoàn toàn khác ngoài phạm vi đã được đánh giá.
- Rủi ro còn lại không được người có thẩm quyền chấp nhận hoặc hoạt động không thể đáp ứng điều kiện bắt buộc.

### 24.2. Từ chối một phương án không nhất thiết từ chối mọi giải pháp

Ví dụ nhóm muốn gửi toàn bộ hành vi học đến đối tác tuyển dụng. Có thể từ chối cách xử lý này; nhóm có thể nghiên cứu **hình thức không dùng dữ liệu cá nhân, số liệu tổng hợp phù hợp hoặc cơ chế người học tự chủ động chia sẻ**. Nhưng phương án thay thế **vẫn phải được đánh giá riêng** theo mục đích và điều kiện thực tế.

### 24.3. Quyết định phải có lý do và đường phản hồi

Người đề xuất cần biết **điều kiện nào chưa đáp ứng, có thể thay đổi phương án ở đâu và ai cần được tham vấn**. Không dùng “privacy không cho” như một thông báo mơ hồ nếu có thể nêu một cách chính xác rằng mục đích, dữ liệu hoặc biện pháp nào chưa được chứng minh.

## 25. Tình huống xuyên suốt A: gợi ý học liệu từ tiến độ

**Bối cảnh giả định:** nền tảng đang dùng mã học viên, mã bài và trạng thái hoàn thành để hiển thị tiến độ. Product muốn đề xuất bài phù hợp sau mỗi lần hoàn thành.

### 25.1. Đề xuất ban đầu

Nhóm đề xuất thu mọi click, thời gian di chuyển chuột, vị trí thiết bị và lịch sử học nhiều năm để AI “hiểu rõ người học”.

Các câu hỏi phê duyệt:

- Kết quả cần là **bài tiếp theo phù hợp**, hay muốn lập hồ sơ người học dài hạn?
- Có thể dùng bài hiện tại và tiến độ khóa đang học không?
- Cần mô hình bên ngoài hay quy tắc nội bộ đã đủ?
- Có tạo nhãn “học yếu” hoặc quyết định ảnh hưởng cơ hội học tập không?
- Dữ liệu cũ có được phép tái sử dụng cho mục đích này không?
- Người học được thông tin, lựa chọn và thực hiện quyền ra sao theo điều kiện áp dụng?

### 25.2. Phương án giảm phạm vi

Nhóm thử phương án chỉ lấy **khóa hiện tại, chủ đề và các bài đã hoàn thành**. Không đưa email, vị trí và dữ liệu con trỏ vào pipeline. Có thể tính gợi ý khi người dùng mở màn hình thay vì tạo và lưu hồ sơ dài hạn.

Kết quả đánh giá có thể là:

- Cần review mục đích và điều kiện xử lý gợi ý học liệu.
- Giữ dữ liệu trong phạm vi khóa hiện tại.
- Không chia sẻ ngoài tổ chức khi chưa có review riêng.
- Xác định retention cho kết quả gợi ý và cách cập nhật khi tiến độ bị sửa.
- Có thông báo và cơ chế lựa chọn nếu điều kiện áp dụng yêu cầu.
- Test API, SDK, job, cache và quyền của học viên.
- Chỉ bật cho nhóm người dùng và nguồn dữ liệu được phê duyệt.

Đây là **phương án minh họa có điều kiện**, không khẳng định chắc chắn một mục đích như vậy luôn được phép.

### 25.3. Acceptance criteria mẫu

~~~gherkin
Feature: Gợi ý học liệu theo mục đích được phê duyệt

  Scenario: Mở tính năng với dữ liệu tối thiểu
    Given mục đích gợi ý cho khóa hiện tại đã được phê duyệt và đủ điều kiện
    And học viên có quyền truy cập khóa đang học
    When học viên mở phần gợi ý
    Then hệ thống chỉ dùng trường và nguồn được duyệt cho mục đích
    And không thu GPS, click vi mô hoặc dữ liệu ngoài khóa
    And kết quả chỉ hiển thị cho đúng chủ thể theo quyền

  Scenario: Client gửi dữ liệu ngoài data contract
    Given một request có advertising_identifier ngoài phạm vi được duyệt
    When API kiểm tra hợp đồng dữ liệu
    Then trường ngoài phạm vi không được lưu hoặc gửi tiếp
    And log không ghi nguyên giá trị dữ liệu bị từ chối

  Scenario: Thay đổi sang phân tích lịch sử dài hạn
    Given bản phê duyệt chỉ bao phủ tiến độ khóa hiện tại
    When một job được cấu hình dùng dữ liệu lịch sử nhiều năm
    Then hoạt động mới không được kích hoạt theo bản phê duyệt cũ
    And hệ thống tạo hoặc chuyển yêu cầu review phạm vi mới
~~~

Test phải được chuyển thành code và điều kiện thực tế đã được đánh giá; không xem một bài test UI đạt là đủ cho mọi luồng.

## 26. Tình huống xuyên suốt B: dùng tiến độ để xét tuyển dụng

**Bối cảnh:** một doanh nghiệp đối tác muốn nhận điểm hoàn thành, thời lượng học và nhãn dự đoán để xếp hạng ứng viên. Họ đề nghị “cứ thêm điều khoản trong thông báo và lấy một checkbox”.

### 26.1. Vì sao đây là đề xuất cần đánh giá sâu?

- **Mục đích:** từ hỗ trợ học tập sang đánh giá cơ hội nghề nghiệp.
- **Bên nhận:** doanh nghiệp ngoài tổ chức có mục đích sử dụng riêng.
- **Hệ quả:** có thể ảnh hưởng cơ hội và danh tiếng.
- **Dữ liệu suy diễn:** điểm/nhãn có thể không chính xác hoặc gây thiên lệch.
- **Bối cảnh thu ban đầu:** học viên có thể chưa kỳ vọng việc dùng dữ liệu để xét tuyển.
- **Quyền và lựa chọn:** có thể cần đánh giá các điều kiện khác nhau tùy luật áp dụng.
- **Minimization:** có thể cung cấp chứng chỉ do học viên chủ động chia sẻ thay vì lịch sử theo dõi chi tiết.

### 26.2. Một quy trình phù hợp có thể đi tới nhiều kết quả

- **Từ chối** việc chuyển dữ liệu chi tiết ngoài mục đích.
- **Yêu cầu giảm phạm vi** về thông tin học viên chủ động cung cấp, sau đánh giá.
- **Hoãn** cho tới khi hoàn tất điều kiện về quyền, tác động và người nhận.
- **Thiết kế lại** thành chức năng học viên tải/xác nhận chứng chỉ của mình; vẫn phải đánh giá tính phù hợp và bảo vệ dữ liệu.

**Không coi checkbox là giải pháp cho mọi rủi ro** và không suy từ ví dụ rằng một phương án cụ thể luôn hợp pháp ở mọi nơi.

## 27. Tình huống xuyên suốt C: phân tích chống gian lận

Một nhóm bảo mật muốn dùng log đăng nhập để phát hiện lạm dụng tài khoản. Mục đích bảo vệ hệ thống có thể khác với marketing hoặc gợi ý, nhưng vẫn cần đánh giá **phạm vi cần thiết**.

### 27.1. Những câu hỏi cần trả lời

- Dấu hiệu nào thật sự cần để phát hiện truy cập trái phép?
- Có cần giữ toàn bộ request body và bài làm không?
- Thời hạn log có phù hợp mục đích bảo mật và nghĩa vụ liên quan?
- Ai được truy cập, có thể dùng log cho quản lý hiệu suất hay không?
- Bên nhận SIEM/APM có nhận định danh hoặc nội dung cá nhân nào?
- Kết quả phát hiện có thể khóa nhầm người hoặc làm mất quyền truy cập không?
- Cơ chế sửa sai, yêu cầu xem xét và quyền áp dụng được hỗ trợ thế nào?

### 27.2. Điểm cần phân biệt

Không phải mọi xử lý bảo mật đều yêu cầu consent; nhưng **không được sử dụng nhãn “security” để gộp mọi loại thu thập không giới hạn**. Quy trình quản trị vẫn phải đánh giá mục đích, dữ liệu tối thiểu, quyền, người nhận và retention.

## 28. Quản lý sự thay đổi sau khi mục đích đã được duyệt

Phê duyệt là **phiên bản có phạm vi**, không phải phép mở rộng vô hạn.

### 28.1. Các trigger cần reopen

- Thêm trường dữ liệu, nguồn mới hoặc độ chi tiết/tần suất.
- Tái sử dụng dữ liệu lịch sử chưa nằm trong phạm vi.
- Thêm nhóm chủ thể, đặc biệt trẻ em.
- Thêm SDK, model, nhà cung cấp hoặc khu vực xử lý.
- Tạo kết quả suy diễn hoặc quyết định có hậu quả mới.
- Mở rộng người xem hoặc quyền export.
- Kéo dài retention hoặc thay đổi nơi lưu và backup.
- Thay đổi căn cứ/điều kiện xử lý, notice hoặc cơ chế lựa chọn.
- Dùng kết quả cho mục đích thứ cấp khác.
- Phát hiện code xử lý khác dữ liệu đã được duyệt.
- Kết quả PIA, kiểm toán hoặc sự cố phát hiện rủi ro mới.

### 28.2. Không tự áp dụng quyết định mới cho dữ liệu cũ

Một bản phê duyệt v2 có thể chỉ áp dụng cho hoạt động từ mốc nhất định. Cần xác định **dữ liệu nào, người dùng nào, mục đích nào và thời điểm nào**; không để job backfill mặc định quét toàn bộ lịch sử.

### 28.3. Đình chỉ hoặc kết thúc mục đích

Nếu phát hiện điều kiện không còn đáp ứng, cần xem việc giới hạn/tạm dừng đúng phạm vi, xử lý dữ liệu đã phát sinh, thông báo/biện pháp theo quy định và cập nhật trạng thái. Khi mục đích kết thúc, xử lý retention, quyền, vendor, model và các bản sao; **không chỉ xóa nút trên giao diện**.

## 29. Phiên bản hóa mục đích và truy vết tới kỹ thuật

Một quyết định cần liên kết được với **phiên bản quy tắc thực thi**.

| Đối tượng | Cần liên kết | Vì sao |
| --- | --- | --- |
| Mục đích/phạm vi | Purpose ID + version | Không dùng quyết định cũ bao phủ hoạt động mới. |
| Quyết định quản trị | Request ID, decision ID, điều kiện | Biết ai phê duyệt điều gì. |
| Data contract | Schema/event/API version | Kiểm soát trường và consumer. |
| Notice | Notice version/locale/audience | Người dùng nhận thông tin nào, khi nào. |
| Consent/lựa chọn | Purpose/choice text version và trạng thái | Không suy mọi lựa chọn cũ tự bao trùm phạm vi mới. |
| Vendor approval | Recipient/contract/configuration | Xác minh luồng chia sẻ thực tế. |
| Retention | Policy version và system mapping | Dữ liệu không giữ ngoài mục đích. |
| PIA/risk review | Assessment ID và biện pháp | Truy vết điều kiện/rủi ro còn lại. |
| Test evidence | Build/deploy và scenario | Chứng minh triển khai phù hợp với quyết định. |
| Change ticket | Diff và trigger review | Biết khi nào cần mở lại đánh giá. |

### 29.1. Truy vết hai chiều

Từ **mục đích** tìm tất cả API, trường, kho và người nhận; từ một **trường/event/job** tìm mục đích đã được duyệt. Nếu một pipeline không xác định được purpose hoặc owner, đó là khoảng trống phải xử lý chứ không tự đặt nhãn “general analytics”.

## 30. Kiểm thử và nghiệm thu trước khi bật mục đích mới

### 30.1. Bộ test quan trọng

| Kịch bản | Kết quả kỳ vọng |
| --- | --- |
| Không có bản quyết định hợp lệ | Không kích hoạt xử lý mới. |
| Bản quyết định có nhưng chưa đạt điều kiện | Giữ trạng thái chưa bật. |
| Thêm trường ngoài data contract | Không thu/lưu/chuyển ngoài phạm vi; log không lộ giá trị. |
| Consumer/vendor mới | Kích hoạt review trước khi chuyển dữ liệu thật. |
| Người dùng chưa lựa chọn/đã từ chối khi mục đích cần consent | Không thực hiện hoạt động cần trạng thái đó. |
| Rút consent hoặc thay đổi lựa chọn | Các điểm xử lý liên quan được cập nhật theo điều kiện. |
| Người dùng đổi tài khoản trên thiết bị | Không nhầm lựa chọn hoặc dữ liệu giữa chủ thể. |
| Job nền và retry | Không dùng trạng thái cũ để bỏ qua hạn chế hiện hành. |
| Truy cập chéo lớp/khóa | Không tiết lộ tài nguyên ngoài quyền. |
| Dữ liệu suy diễn sai | Có đường đính chính/tính lại và giới hạn hậu quả. |
| Retention job | Dữ liệu được xử lý theo lịch và ngoại lệ đã phê duyệt. |
| Khôi phục backup | Không tái kích hoạt xử lý đã dừng hoặc dữ liệu bị hạn chế trái chính sách. |
| Notice/choice theo locale | Nội dung và phạm vi đúng người dùng, không suy đã đồng ý. |
| Bản export | Chỉ dữ liệu/đối tượng được phép và điểm đến an toàn. |

### 30.2. Kiểm thử quyền và thực tế, không chỉ cấu hình

Một file policy đúng nhưng code bỏ qua policy vẫn là thất bại. Cần kiểm tra các điểm **UI, API, SDK, hàng đợi, ETL, warehouse, model, export và vendor** theo kiến trúc thật.

### 30.3. Kết luận readiness có bằng chứng

Trước khi chuyển Active, nên biết:

- Điều kiện phê duyệt nào đã hoàn tất, bằng chứng nào đi kèm.
- Những test nào đã chạy cho phiên bản triển khai cụ thể.
- Các ngoại lệ có người chịu trách nhiệm và được quyết định hợp lệ chưa.
- Những rủi ro nào chưa xử lý và liệu có phải chặn release không.
- Có phương án dừng/rollback và giám sát phù hợp không.

Không “tick pass” khi một điều kiện chưa được xác minh.

## 31. Giám sát mục đích trong vận hành

Ngay cả sau phê duyệt, hoạt động có thể bị **trôi khỏi mục đích (purpose drift)**.

### 31.1. Dấu hiệu drift

- Event xuất hiện trường không có trong danh sách được duyệt.
- ETL dùng dữ liệu cho một báo cáo hoặc model mới.
- Một vendor SDK đổi mặc định và thu nhiều hơn.
- Nhóm khác lấy data mart dùng cho tuyển chọn/marketing.
- Tính năng mở sang khu vực hoặc nhóm trẻ em mới.
- Dữ liệu lưu quá thời hạn vì job dọn thất bại.
- Người dùng từ chối nhưng hệ thống vẫn gửi event.
- Notice đã đổi nhưng hệ thống chưa đổi, hoặc ngược lại.

### 31.2. Cách giám sát phù hợp

- So sánh schema và consumer thực tế với data contract.
- Kiểm tra cấu hình, quyền và đường dữ liệu ra bên ngoài.
- Theo dõi retention và dữ liệu còn quá hạn.
- Kiểm thử định kỳ những trạng thái lựa chọn và DSAR.
- Dùng change review cho SDK/model/vendor.
- Có cơ chế báo rủi ro và xử lý sai lệch với owner.
- Không tạo thêm dữ liệu cá nhân quá mức chỉ để đo chất lượng quản trị.

### 31.3. Dùng kết quả để sửa hoạt động thực tế

Nếu phát hiện một job dùng dữ liệu ngoài phạm vi, **không chỉ sửa danh mục mục đích để khớp với hành vi đang sai**. Cần đánh giá hoạt động, giảm tác động, xác định nghĩa vụ liên quan, sửa code/cấu hình và cập nhật tài liệu sau quyết định thích hợp.

## 32. Đo hiệu quả quy trình phê duyệt

| Chỉ số | Cách đo tham khảo | Cảnh báo |
| --- | --- | --- |
| **Tỷ lệ thay đổi được screening** | Thay đổi có liên quan đã đánh giá / thay đổi đã nhận diện. | Không bỏ SDK, ETL, model và vendor ra khỏi mẫu số. |
| **Tỷ lệ hồ sơ đủ nguồn sự thật** | Yêu cầu có inventory/flow/owner được xác minh / yêu cầu trong phạm vi. | Không coi việc đính kèm sơ đồ lỗi thời là đạt. |
| **Tỷ lệ được xét phương án giảm dữ liệu** | Đề xuất có đánh giá phương án ít dữ liệu hơn. | Không đo số trang, đo chất lượng lý do. |
| **Số quyết định có điều kiện chưa hoàn thành** | Các điều kiện đang chờ trước processing activation. | Không cho trạng thái approved che blocker. |
| **Tỷ lệ release qua gate** | Phiên bản có test/điều kiện đầy đủ / bản bật xử lý mới. | Cần kiểm tra kỹ thuật chứ không chỉ checkbox. |
| **Số trường/người nhận ngoài phạm vi** | Drift được phát hiện qua schema/flow review. | Tăng có thể vì giám sát tốt hơn. |
| **Tỷ lệ mục đích có owner và retention** | Danh mục mục đích có người phụ trách/lịch giữ. | Không coi “N/A” không giải thích là hợp lệ. |
| **Thời gian đến quyết định** | Từ đề xuất đầy đủ đến kết luận theo loại thay đổi. | Không dùng tốc độ để bỏ qua đánh giá. |
| **Số lần re-review do thay đổi** | Trường, người nhận, phạm vi, PIA và quyền thay đổi. | Ít re-review không tự là tốt. |
| **Kết quả quyền/sự cố liên quan mục đích** | Những trường hợp thực tế phát hiện sai mục đích. | Gắn nguyên nhân và khắc phục, không chỉ đếm ticket. |

Quy trình tốt không phải quy trình phê duyệt **nhiều đề xuất nhất**; đó là quy trình **ngăn hoạt động không phù hợp và giúp phương án hợp lệ được triển khai rõ ràng, đúng phạm vi**.

## 33. Những ngộ nhận thường gặp

| Ngộ nhận | Vấn đề | Cách làm phù hợp |
| --- | --- | --- |
| **“Dữ liệu đã có nên dùng lại được.”** | Mục đích và điều kiện ban đầu có thể khác. | Đánh giá tái sử dụng, phạm vi và quyền. |
| **“Chỉ cần sửa privacy notice.”** | Văn bản không tự hợp pháp hóa hoạt động. | Review mục đích, điều kiện, rủi ro và thực thi. |
| **“Có checkbox consent là đủ.”** | Consent có phạm vi và có thể không phù hợp; quyền khác vẫn áp dụng. | Đánh giá căn cứ, minh bạch, lựa chọn và biện pháp. |
| **“Không thu dữ liệu mới thì không cần review.”** | Tái sử dụng và kết hợp dữ liệu cũ vẫn có tác động. | Trigger khi đổi kết quả, người nhận hoặc mục đích. |
| **“Chỉ đổi vendor nên không liên quan privacy.”** | Người nhận và vùng xử lý có thể đổi. | Đánh giá vendor, data flow và điều kiện. |
| **“Product thích thì Product tự duyệt.”** | Có thể thiếu kiểm tra chuyên môn/thẩm quyền. | RACI và separation of duties phù hợp. |
| **“Privacy Officer ký là xong.”** | Code, SDK, quyền hoặc retention có thể sai. | Tách quyết định và release readiness. |
| **“Mục đích phân tích bao trùm mọi AI.”** | Output, hậu quả và nguồn mới có thể khác. | Ghi mục đích cụ thể và trigger mở rộng. |
| **“Lưu thêm vì có thể có ích về sau.”** | Không chứng minh nhu cầu hoặc thời hạn. | Đánh giá mục đích hiện tại và minimization. |
| **“Chúng tôi chỉ chia sẻ dữ liệu đã hash.”** | Hash có thể cho phép liên kết, chưa chắc ẩn danh. | Xem nguồn bổ trợ, người nhận và tái nhận diện. |
| **“Phê duyệt một lần là vĩnh viễn.”** | Phạm vi, công nghệ và luật thay đổi. | Versioned decision và re-review. |
| **“Xóa tại DB chính là đủ.”** | Dữ liệu ở warehouse, log, backup và vendor. | Truy vết vòng đời và điều kiện xóa. |
| **“Không có phản hồi khiếu nại nên rủi ro thấp.”** | Có thể chưa phát hiện hoặc người dùng không biết. | Rà soát thực tế, giám sát và kiểm tra hậu quả. |
| **“Hồ sơ đã approved thì chạy backfill toàn bộ.”** | Dữ liệu lịch sử có thể ngoài phạm vi. | Gate riêng cho historical reuse. |

## 34. Bài tập thực hành: xét duyệt một mục đích đề xuất

**Đề bài:** Một nền tảng học tập muốn dùng dữ liệu bài hoàn thành, thời gian đăng nhập và ghi chú hỗ trợ để tính “chỉ số phù hợp nghề nghiệp”, sau đó gửi bảng xếp hạng cho một đối tác tuyển dụng. Product mô tả lợi ích là “hỗ trợ học viên tìm việc”; kỹ thuật nói có thể hoàn thành nhanh vì dữ liệu đã có. Nhóm đề xuất bổ sung điều khoản trong notice và nút “Tôi đồng ý”.

### 34.1. Các nhóm câu hỏi cần đặt

**Mục đích:** Đầu ra thật là hỗ trợ cá nhân lựa chọn việc làm hay đánh giá ứng viên cho bên thứ ba? Ai dùng kết quả để quyết định?

**Dữ liệu:** Ghi chú hỗ trợ có thật sự cần? Có nội dung nhạy cảm, người khác hoặc dữ liệu thu trong bối cảnh không liên quan không? Có thể dùng chứng chỉ mà học viên tự chọn chia sẻ không?

**Nguồn và thời gian:** Dữ liệu cũ được thu với thông tin/điều kiện nào? Có đang xin quyền sử dụng hồi tố không?

**Căn cứ và quyền:** Hoạt động có những điều kiện xử lý, hạn chế, minh bạch và lựa chọn nào theo luật áp dụng? Consent đề xuất có đáp ứng các điều kiện trong bối cảnh quan hệ giữa nền tảng và học viên không?

**Hệ quả:** Điểm dự đoán có sai lệch, thiên lệch, ảnh hưởng cơ hội hoặc tạo nhãn bất lợi không?

**Bên nhận:** Đối tác sử dụng điểm cho mục đích gì, giữ bao lâu, có chia sẻ tiếp không, có đáp ứng quyền không?

**Kỹ thuật:** Luồng nào tạo điểm, ai truy cập, có kiểm tra tính đúng, giảm dữ liệu, retention, đính chính và rollback không?

**Phê duyệt:** Có cần PIA/DPIA hoặc đánh giá chuyên môn bổ sung? Ai đủ thẩm quyền quyết định? Những điều kiện nào phải hoàn tất trước release?

### 34.2. Một kết luận mẫu có điều kiện

Không nên phê duyệt đề xuất **như mô tả hiện tại** chỉ vì dữ liệu đã có và có checkbox. Có thể:

1. Yêu cầu **làm rõ mục đích** và người quyết định.
2. Tạm ngừng mọi luồng gửi dữ liệu cho bên tuyển dụng khi chưa đủ điều kiện.
3. Đánh giá một giải pháp ít xâm lấn hơn, chẳng hạn học viên tự chủ động chia sẻ chứng chỉ.
4. Xem xét dữ liệu nguồn, căn cứ, quyền, rủi ro và nhà cung cấp theo bối cảnh.
5. Nếu đề xuất được thiết kế lại, mở bản review mới; **không coi phương án thay thế tự động hợp lệ**.

Kết luận này minh họa **cách ra quyết định có căn cứ và giữ release gate**, không xác nhận một nghĩa vụ pháp lý cụ thể.

## 35. Câu hỏi tự kiểm tra

**Câu 1.** Thêm một màn hình mới nhưng dùng dữ liệu đúng mục đích cũ có luôn là mục đích mới?

*Gợi ý:* Không nhất thiết. Cần xem kết quả, dữ liệu, người nhận, quyền và tác động thực tế; một thay đổi phương tiện vẫn có thể kích hoạt review khác.

**Câu 2.** Dữ liệu đã thu hợp lệ cho tiến độ có được dùng tự động để tuyển dụng?

*Gợi ý:* Không. Cần đánh giá mục đích khác, điều kiện tái sử dụng, người nhận, hậu quả, minh bạch và quyền.

**Câu 3.** Nếu tất cả người dùng nhấn “Tôi đã đọc notice” thì có đồng nghĩa mọi người consent cho mục đích mới?

*Gợi ý:* Không. Thông báo và sự đồng ý là hai việc khác nhau, và consent chỉ phù hợp trong những điều kiện áp dụng.

**Câu 4.** RACI có phải sơ đồ trách nhiệm pháp lý bắt buộc mọi tổ chức dùng giống nhau?

*Gợi ý:* Không. Đây là công cụ phân định công việc; cần tùy chỉnh theo tổ chức và nghĩa vụ pháp lý thực tế.

**Câu 5.** Vì sao phê duyệt phải gắn với phiên bản dữ liệu và phạm vi?

*Gợi ý:* Để không dùng một quyết định hẹp cho trường, người nhận, mục đích hoặc dữ liệu lịch sử ngoài phạm vi.

**Câu 6.** Có thể bắt đầu job xử lý thật khi mục đích “ConditionallyApproved” nhưng chưa xong test quyền và retention?

*Gợi ý:* Không chỉ dựa vào trạng thái ấy. Các điều kiện trước xử lý phải được hoàn tất và kiểm chứng theo quy trình.

**Câu 7.** Khi nào nên sàng lọc PIA/DPIA?

*Gợi ý:* Từ khi đề xuất, theo luật, dữ liệu, quy mô, công nghệ, hệ quả và mức rủi ro; không chờ sát release.

**Câu 8.** Việc dùng một vendor đã có hợp đồng có tự bao phủ một mục đích mới?

*Gợi ý:* Không. Phải xem hợp đồng, vai trò, dữ liệu chuyển, mục đích, khu vực và các điều kiện mới.

**Câu 9.** Vì sao deletion/retention cần được đánh giá trước khi phê duyệt mục đích?

*Gợi ý:* Dữ liệu có thể lan sang warehouse, AI model, log, backup và bên nhận; nếu không thiết kế vòng đời từ đầu sẽ khó thực thi quyền.

**Câu 10.** Một mục đích đã active, nhưng SDK bắt đầu thu thêm trường. Cần làm gì?

*Gợi ý:* Xem như trigger thay đổi, đối chiếu phạm vi được duyệt, giảm tác động nếu cần, review và kiểm thử trước khi cho phép xử lý ngoài phạm vi.

## 36. Checklist trước quyết định và trước phát hành

### 36.1. Trước khi ký quyết định

- [ ] Mục đích được diễn đạt **cụ thể, có giới hạn và có kết quả quan sát được**.
- [ ] Đã xác định người đề xuất, owner, người đánh giá và cấp có thẩm quyền.
- [ ] Có mô tả mục đích ban đầu, mục đích mới và mối quan hệ giữa chúng.
- [ ] Đã tách dữ liệu mới, dữ liệu lịch sử, dữ liệu nhận gián tiếp và dữ liệu suy diễn.
- [ ] Đã đối chiếu data inventory và data flow map với hệ thống thực tế.
- [ ] Đã xác định nhóm chủ thể, bao gồm trẻ em hoặc đối tượng cần bảo vệ khi có.
- [ ] Có đánh giá điều kiện xử lý và khả năng tái sử dụng theo luật áp dụng.
- [ ] Consent không được dùng như lối tắt hoặc bằng chứng thay thế minh bạch.
- [ ] Có phân tích sự cần thiết, tính tương xứng và phương án ít dữ liệu hơn.
- [ ] Đã xác định loại dữ liệu, độ chính xác, tần suất, người nhận và retention.
- [ ] Đã xem mô hình AI/suy diễn, độ tin cậy, hậu quả và quyết định tự động.
- [ ] Nhà cung cấp, bên nhận và chuyển giao liên quan đã được rà soát.
- [ ] Những quyền, thông báo và lựa chọn cần hỗ trợ đã được xác định.
- [ ] Đã sàng lọc PIA/DPIA hoặc đánh giá rủi ro theo trường hợp.
- [ ] Rủi ro còn lại có bằng chứng/giả định và người chịu trách nhiệm.
- [ ] Hồ sơ phê duyệt ghi phạm vi, phiên bản, điều kiện, owner và trigger re-review.
- [ ] Những mục chưa xác minh được ghi rõ là **chờ**, không tự coi là thông qua.

### 36.2. Trước khi bật mục đích mới trên dữ liệu thật

- [ ] Quyết định còn hiệu lực và trùng **phiên bản, chủ thể, mục đích, dữ liệu và người nhận** đang triển khai.
- [ ] Data contract/schema không phát sinh trường ngoài phạm vi.
- [ ] API, SDK, job, ETL, warehouse và vendor có kiểm soát đúng điểm.
- [ ] Quyền truy cập và export được kiểm thử theo tài nguyên.
- [ ] Notice/các thông tin theo ngữ cảnh đúng hoạt động và đã được công bố/truyền đạt khi cần.
- [ ] Nếu mục đích dựa trên consent, kiểm tra trạng thái trước xử lý và hỗ trợ thay đổi/rút lại theo điều kiện.
- [ ] Retention, data lineage, sửa/xóa và bản sao có thiết kế/test phù hợp.
- [ ] Dữ liệu lịch sử không bị tự động backfill vượt phạm vi phê duyệt.
- [ ] Vendor chỉ nhận trường, vùng và mục đích trong phạm vi đã đánh giá.
- [ ] Các trường hợp lỗi, retry, mất kết nối và restore không bỏ qua điều kiện.
- [ ] Có bằng chứng test, giám sát drift, owner trực vận hành và runbook phản ứng.
- [ ] Các blocker đã hoàn tất hoặc đã có quyết định phù hợp; không đổi cờ status để che thiếu sót.
- [ ] Có kế hoạch dừng hoặc hạn chế đúng phạm vi nếu điều kiện không còn đáp ứng.

## 37. Tổng kết

**Quy trình phê duyệt mục đích mới** bảo đảm một nhu cầu nghiệp vụ **không tự trở thành quyền sử dụng dữ liệu cá nhân**. Tổ chức cần đối chiếu mục đích cũ và mới, xem xét dữ liệu đã thu, khả năng tái sử dụng, sự cần thiết, căn cứ/điều kiện xử lý, minh bạch, quyền, người nhận, retention và tác động đối với cá nhân trước khi đưa hoạt động mới vào hệ thống.

Một quy trình mạnh có **đầu vào rõ ràng, trách nhiệm và thẩm quyền phân định, screening, đánh giá chuyên môn, phương án ít xâm lấn, PIA/DPIA khi cần, quyết định có điều kiện, release gate, kiểm thử và giám sát thay đổi**. Kết quả không chỉ nằm trên giấy: từng điều kiện phải có thể truy vết tới **API, SDK, job, kho dữ liệu, lựa chọn, thông báo, bên nhận, xóa và vận hành**.

Trong **SECURITY_DATA_PROTECTION_PRIVACY**, quản trị mục đích là mắt xích của **Privacy by Design** xuyên toàn bộ vòng đời dữ liệu: **xác định vì sao cần dữ liệu trước, giảm lượng thu, giải thích trung thực, thực thi quyền và giới hạn chia sẻ/lưu giữ, rồi đánh giá lại khi mục đích hoặc rủi ro thay đổi**.

**Kết luận quan trọng:** Một mục đích mới chỉ nên được kích hoạt khi **có quyết định đúng thẩm quyền, đủ điều kiện áp dụng và hệ thống đã chứng minh có thể xử lý dữ liệu đúng phạm vi được duyệt**. Nếu thiếu một trong ba, câu trả lời phù hợp không phải “sửa policy cho khớp”, mà là **làm rõ, thiết kế lại, hoãn hoặc dừng hoạt động mới**.
