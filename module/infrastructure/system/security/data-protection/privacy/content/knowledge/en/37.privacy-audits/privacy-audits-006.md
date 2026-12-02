# Rà soát nhà cung cấp: Đánh giá và audit rủi ro quyền riêng tư trong chuỗi xử lý dữ liệu

## 1. Bối cảnh: dữ liệu cá nhân không dừng lại ở hệ thống nội bộ

Một sản phẩm triển khai nền tảng chăm sóc khách hàng SaaS, bộ công cụ phân tích hành vi, dịch vụ gửi email và nơi lưu trữ đám mây. Mỗi nhà cung cấp có thể nhận một tập dữ liệu khác nhau: tên, email, nội dung ticket, địa chỉ IP, lịch sử sự kiện, bản ghi tương tác, hoặc dữ liệu nhạy cảm hơn khi nhân viên vô tình gửi lên công cụ hỗ trợ. Dù ứng dụng nguồn có thiết kế phân quyền tốt, **một tích hợp với bên ngoài vẫn tạo ra điểm thu thập, chia sẻ, lưu giữ và sử dụng dữ liệu mới**.

Nếu không rà soát trước khi ký hợp đồng hoặc triển khai SDK, tổ chức có thể gặp các tình huống:

- Dữ liệu được gửi cho nhà cung cấp ở một quốc gia hoặc mục đích chưa được phê duyệt.
- Dữ liệu khách hàng xuất hiện trong log, support ticket hoặc hệ thống AI của bên nhận.
- Nhà cung cấp dùng thêm một bên xử lý phụ mà tổ chức không biết.
- Không có quy trình hỗ trợ yêu cầu truy cập hoặc xóa dữ liệu của chủ thể.
- Tổ chức ngừng dùng dịch vụ nhưng dữ liệu vẫn còn trong backup, bản export và hệ thống nhà thầu phụ.
- Nhà cung cấp gặp sự cố nhưng không thông báo theo thời hạn, kênh hoặc nội dung mà tổ chức cần để thực hiện nghĩa vụ của mình.

**Rà soát nhà cung cấp (vendor privacy review / third-party privacy due diligence)** là quá trình xác định và xác minh xem một bên được dự định sử dụng hoặc đang sử dụng có phù hợp với mục đích xử lý dữ liệu, nghĩa vụ bảo vệ quyền riêng tư và mức rủi ro mà tổ chức chấp nhận hay không. Đây không chỉ là xem một chứng chỉ bảo mật hoặc cho nhà cung cấp tự đánh dấu “compliant”.

Bài học nằm trong chương **Đánh giá và audit** của module `SECURITY_DATA_PROTECTION_PRIVACY`. Chủ đề gắn chặt với toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu, quyền của chủ thể, đánh giá tác động quyền riêng tư và kiểm chứng bằng bằng chứng.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện loại quan hệ với nhà cung cấp và xác định luồng dữ liệu cá nhân đi qua bên thứ ba.
2. Phân loại nhà cung cấp theo mức độ rủi ro dựa trên dữ liệu, mục đích, quy mô, khả năng liên kết và mức độ quan trọng.
3. Xây bộ câu hỏi due diligence, đánh giá bằng chứng kỹ thuật, tổ chức và hợp đồng.
4. Hiểu vai trò của DPA, các điều khoản sử dụng dữ liệu, bên xử lý phụ, chuyển dữ liệu xuyên biên giới và nghĩa vụ thông báo sự cố.
5. Kết nối kiểm soát nhà cung cấp với yêu cầu của chủ thể dữ liệu, retention, xóa dữ liệu, PIA/DPIA và audit.
6. Lập quyết định phê duyệt có điều kiện, quản lý ngoại lệ, theo dõi thay đổi và kết thúc hợp tác có kiểm chứng.

## 2. Nhà cung cấp nào cần được rà soát?

“Nhà cung cấp” trong bài không chỉ là doanh nghiệp lưu cơ sở dữ liệu. Bất kỳ đối tác, công cụ hoặc dịch vụ nào **được cấp quyền truy cập, nhận, tạo ra, lưu giữ, xử lý, phân tích hoặc hỗ trợ xử lý dữ liệu cá nhân** đều có thể nằm trong phạm vi.

| Nhóm | Ví dụ về dữ liệu có thể liên quan | Rủi ro cần chú ý |
| --- | --- | --- |
| Cloud hosting / managed database | Hồ sơ khách hàng, backup, log, khóa quản lý | Vị trí dữ liệu, phân quyền quản trị, backup, xóa |
| CRM / chăm sóc khách hàng | Tên, liên hệ, nội dung yêu cầu, ghi chú | Quyền nhân viên hỗ trợ, mục đích sử dụng, export |
| Email/SMS/push provider | Địa chỉ nhận, nội dung thông báo, trạng thái gửi | Bên nhận phụ, metadata, nhầm người nhận, retention |
| Analytics/marketing SDK | IP, thiết bị, hành vi, sự kiện chuyển đổi | Theo dõi, fingerprint, sử dụng lại, chia sẻ xuyên bối cảnh |
| Thanh toán/chống gian lận | Định danh giao dịch, thông tin tài chính cần thiết | Dữ liệu nhạy cảm, phân vai pháp lý, mục đích thứ cấp |
| SaaS nhân sự | Hồ sơ nhân viên, đánh giá công việc | Phạm vi người lao động, dữ liệu nhạy cảm, quyền truy cập |
| Dịch vụ AI/ML | Prompt, tài liệu, hội thoại, file và output | Sử dụng dữ liệu để huấn luyện, retention, logging, subprocessor |
| Dịch vụ vận chuyển | Tên, số liên hệ, địa chỉ giao hàng | Chia sẻ đúng đơn, chấm dứt truy cập sau giao |
| Call center/outsourcing | Nội dung hội thoại, ticket, hồ sơ hỗ trợ | Người thao tác thực, ghi âm, giám sát và xuất dữ liệu |
| Observability/security tools | Log, trace, IP, user ID, crash report | Dữ liệu phát sinh không chủ ý trong payload kỹ thuật |

Không phải mọi nhà cung cấp đều có rủi ro tương đương. Ví dụ dịch vụ cấp ảnh tĩnh công khai không nhận dữ liệu cá nhân ngoài metadata mạng khác với nhà cung cấp SaaS lưu hồ sơ y tế. Nhưng cũng không nên kết luận một công cụ “không có PII” chỉ vì hợp đồng không yêu cầu trường tên: địa chỉ IP, ID thiết bị, nội dung log, tài khoản nhân viên hoặc metadata có thể vẫn liên kết đến cá nhân.

**Phải xem luồng dữ liệu thực tế, không chỉ tên sản phẩm hoặc bảng mô tả marketing.**

## 3. Rà soát nhà cung cấp không đồng nghĩa audit an ninh

Hoạt động đánh giá liên quan nhau nhưng có mục tiêu khác nhau:

| Hoạt động | Câu hỏi trọng tâm | Giá trị đối với quyền riêng tư |
| --- | --- | --- |
| Vendor privacy review | Bên nhận dùng dữ liệu gì, để làm gì, theo điều kiện nào? | Đánh giá mục đích, tính tối thiểu, quyền chủ thể, retention và chia sẻ |
| Security assessment | Nhà cung cấp bảo vệ tính bí mật, toàn vẹn, sẵn có như thế nào? | Bằng chứng IAM, mã hóa, mạng, log, backup và ứng phó |
| Contract/legal review | Trách nhiệm, nghĩa vụ, thẩm quyền và cơ chế thực thi là gì? | Điều khoản xử lý dữ liệu, sự cố, audit, subprocessor, xóa |
| PIA/DPIA | Hoạt động xử lý tác động thế nào đến quyền của cá nhân? | Xem xét toàn bộ luồng, tính cần thiết, rủi ro còn lại |
| Operational audit | Những kiểm soát đã cam kết có thực sự hoạt động? | Kiểm tra cấu hình, bằng chứng, kết quả thử nghiệm và ngoại lệ |
| Vendor performance review | Dịch vụ có đáp ứng SLA/chất lượng không? | Gián tiếp ảnh hưởng dữ liệu nếu mất, sửa hoặc không thể sử dụng |

Một báo cáo kiểm toán an ninh có thể cho biết nhà cung cấp có quy trình kiểm soát truy cập. Nó **không tự chứng minh** nhà cung cấp chỉ thu thập đúng mục đích, không dùng dữ liệu cho quảng cáo hoặc xóa dữ liệu theo yêu cầu. Rà soát quyền riêng tư phải bổ sung các câu hỏi này.

## 4. Xác định vai trò của các bên trước khi đánh giá

Cách một bên được phép sử dụng dữ liệu và nghĩa vụ của họ có thể phụ thuộc vai trò pháp lý, cấu trúc hợp tác và quy định áp dụng.

- **Bên quyết định mục đích và phương tiện xử lý (controller hoặc vai trò tương đương):** quyết định tại sao và các phương tiện thiết yếu của hoạt động xử lý, theo định nghĩa cụ thể của khuôn khổ áp dụng.
- **Bên xử lý thay mặt (processor hoặc vai trò tương đương):** xử lý dữ liệu theo chỉ dẫn và phạm vi được xác định của bên có trách nhiệm, theo luật và hợp đồng liên quan.
- **Bên xử lý phụ (subprocessor):** một bên khác được bên xử lý thuê hoặc sử dụng để thực hiện một phần hoạt động xử lý.
- **Bên nhận độc lập hoặc các bên cùng quyết định:** trong một số quan hệ, bên nhận tự xác định mục đích hoặc các bên cùng quyết định mục đích/phương tiện; trách nhiệm không thể được xác định chỉ bằng việc viết “processor” trên hợp đồng.

Ví dụ: dịch vụ gửi email có thể xử lý danh sách người nhận theo chỉ dẫn của tổ chức, nhưng một nhà cung cấp quảng cáo có thể sử dụng một số dữ liệu cho mục đích do chính họ quyết định. Hai quan hệ này có thể đòi hỏi cấu trúc thông báo, cơ sở xử lý và điều khoản trách nhiệm khác nhau.

### Câu hỏi nhận diện vai trò

1. Ai chọn mục đích thu thập và mục đích sử dụng dữ liệu?
2. Nhà cung cấp có được dùng dữ liệu cho nghiên cứu, tối ưu sản phẩm, quảng cáo hoặc huấn luyện mô hình riêng không?
3. Ai quyết định loại dữ liệu, thời gian giữ, người có quyền truy cập và bên nhận tiếp theo?
4. Nhà cung cấp có thể tự kết hợp dữ liệu với hồ sơ của khách hàng khác không?
5. Nhà cung cấp có nghĩa vụ riêng với chủ thể dữ liệu hoặc cơ quan quản lý không?
6. Quan hệ có thay đổi theo từng hoạt động xử lý không?

**Một nhà cung cấp có thể có các vai trò khác nhau cho các hoạt động khác nhau.** Cần ghi vai trò theo **mục đích và luồng xử lý cụ thể**, tránh gắn nhãn chung rồi suy diễn mọi nghĩa vụ.

## 5. Vòng đời rà soát nhà cung cấp

Rà soát không chỉ xảy ra một lần lúc ký hợp đồng. Một vòng đời có thể gồm:

```mermaid
flowchart TD
    A[Nhu cầu sử dụng nhà cung cấp] --> B[Đăng ký vendor và screening dữ liệu]
    B --> C{Có dữ liệu cá nhân hoặc truy cập hệ thống?}
    C -->|Có| D[Phân loại rủi ro, thu thập chứng cứ]
    C -->|Không rõ| E[Làm rõ luồng dữ liệu và metadata]
    E --> D
    C -->|Không và đã xác minh| F[Ghi kết luận screening và điều kiện rà soát lại]
    D --> G[Đánh giá privacy, security, legal và PIA/DPIA khi phù hợp]
    G --> H{Kiểm soát/điều kiện đã đáp ứng?}
    H -->|Chưa| I[Biện pháp, ngoại lệ hoặc chọn nhà cung cấp khác]
    I --> G
    H -->|Đủ điều kiện| J[Phê duyệt, ký hợp đồng, cấu hình tích hợp]
    J --> K[Kiểm thử payload, quyền, lưu giữ và xóa]
    K --> L[Giám sát định kỳ, thay đổi, sự cố]
    L --> M{Gia hạn, thay đổi hoặc kết thúc?}
    M -->|Thay đổi/gia hạn| D
    M -->|Kết thúc| N[Thu hồi quyền, xuất/xóa dữ liệu, chứng cứ đóng]
    F --> O[Theo dõi thay đổi nhu cầu]
```

Các bước có thể tiến hành song song, nhưng không nên cấp quyền production, gửi dữ liệu thật hoặc nhúng SDK trước khi những điều kiện bắt buộc được giải quyết. Việc thử nghiệm bằng dữ liệu tổng hợp có thể phục vụ đánh giá mà không mở rộng phạm vi dữ liệu cá nhân.

### Các cổng quyết định

| Giai đoạn | Điều kiện cần rõ | Bằng chứng đầu ra |
| --- | --- | --- |
| Screening | Có nhận dữ liệu cá nhân hay không? Thuộc nhóm nào? | Phiếu screening, owner, sơ đồ luồng |
| Risk tiering | Rủi ro thấp/trung bình/cao theo tiêu chí nào? | Risk tier, lý do và phạm vi |
| Due diligence | Đã xem xét bằng chứng thực tế và khoảng trống? | Questionnaire, tài liệu, risk register |
| Legal/Privacy approval | Vai trò, hợp đồng, căn cứ và nghĩa vụ có phù hợp? | Quyết định phê duyệt/điều kiện |
| Technical onboarding | Payload, quyền truy cập, cấu hình có đúng giới hạn? | Test và cấu hình đã phê duyệt |
| Monitoring | Thay đổi nào cần xem xét lại? | Lịch review, event log, evidence mới |
| Offboarding | Quyền, bản sao và nghĩa vụ dữ liệu đã được xử lý? | Checklist thu hồi/xóa/di chuyển |

## 6. Đăng ký và kiểm kê vendor trước khi hỏi chứng chỉ

Doanh nghiệp thường có các công cụ được một nhóm mua hoặc cài mà nhóm privacy chưa biết, gọi là **shadow IT/shadow SaaS**. Khi không có danh mục vendor, tổ chức khó xác định bên nhận dữ liệu, đánh giá sự cố hoặc thực hiện yêu cầu xóa.

Một bản ghi nhà cung cấp tối thiểu nên có:

| Trường | Ý nghĩa |
| --- | --- |
| Vendor ID và tên pháp nhân | Phân biệt sản phẩm với công ty/hợp đồng chịu trách nhiệm |
| Business owner | Người nội bộ chịu trách nhiệm nhu cầu, chi phí và dữ liệu |
| Technical owner | Người quản lý tích hợp, tài khoản kỹ thuật và thay đổi |
| Privacy/security/legal reviewers | Đầu mối đánh giá và phê duyệt |
| Dịch vụ/tính năng đang dùng | Không suy diễn mọi dịch vụ của vendor dùng cùng dữ liệu |
| Mục đích xử lý | Cụ thể, được phê duyệt và gắn với tính năng |
| Loại dữ liệu và nhóm chủ thể | Nhân viên, khách hàng, dữ liệu nhạy cảm, log, ID |
| Nguồn, hệ thống đích và nơi lưu | Data flow, quốc gia, cloud region, backup |
| Vai trò pháp lý | Controller/processor/joint roles hoặc tương đương theo từng mục đích |
| Subprocessor và bên nhận tiếp | Danh mục, điều kiện thêm mới, chuyển dữ liệu |
| Hợp đồng và kỳ hạn | DPA/điều khoản, gia hạn, termination notice |
| Mức rủi ro, quyết định, ngoại lệ | Căn cứ và điều kiện phê duyệt |
| Review date và trigger | Lần xem xét gần nhất, lần tiếp theo, thay đổi cần đánh giá |
| Exit plan | Cách lấy lại dữ liệu, xóa, xác nhận và thu hồi truy cập |

Không đưa các khóa truy cập, danh sách hồ sơ khách hoặc dữ liệu nhạy cảm không cần thiết vào bảng inventory. Danh mục vendor cũng cần phân quyền và có chủ sở hữu.

## 7. Phân loại mức rủi ro để ưu tiên độ sâu đánh giá

**Risk-based review** giúp đầu tư công sức đúng chỗ. Một nhà cung cấp chỉ nhận metadata kỹ thuật tối thiểu khác với dịch vụ lưu hồ sơ sức khỏe hàng triệu người hoặc có quyền admin tới production.

### Những chiều nên xem xét

1. **Độ nhạy cảm:** dữ liệu định danh trực tiếp, tài chính, sức khỏe, vị trí chính xác, thông tin trẻ em hoặc nhóm dễ bị tổn thương.
2. **Quy mô:** số chủ thể, số bản ghi, tần suất, số hệ thống được truy cập.
3. **Khả năng liên kết:** nhà cung cấp có nhận ID ổn định, profile, cookie, fingerprint hoặc nhiều nguồn dữ liệu để tái định danh không?
4. **Mục đích xử lý:** lưu trữ thay mặt, hỗ trợ dịch vụ, phân tích, quảng cáo, mô hình tự động hoặc sử dụng thứ cấp.
5. **Quyền kỹ thuật:** read-only, export, admin, kết nối production, khả năng truy cập khóa hoặc backup.
6. **Thời hạn lưu:** sự kiện ngắn hạn hay lịch sử dài hạn, có bản sao ngoài hệ thống không?
7. **Bên nhận tiếp và địa điểm:** số subprocessor, chuyển xuyên biên giới, remote support.
8. **Hậu quả sự cố:** thiệt hại tới chủ thể, tính sẵn có của dịch vụ, khả năng khắc phục.
9. **Khả năng kiểm chứng:** mức minh bạch, bằng chứng được đánh giá độc lập, quyền audit và lịch sử sự cố.
10. **Khả năng thay thế/thoát:** có thể thu hồi dữ liệu và quyền nhanh, tránh lock-in hay không?

### Ví dụ phân tầng nội bộ

| Mức tham khảo | Đặc trưng | Hướng rà soát |
| --- | --- | --- |
| Thấp | Không hoặc rất ít dữ liệu cá nhân, quyền hẹp, thời hạn ngắn | Screening, xác nhận luồng và điều kiện thay đổi |
| Trung bình | Dữ liệu cá nhân thông thường, tích hợp sản xuất, quy mô có hạn | Questionnaire + chứng cứ, hợp đồng, kiểm thử cấu hình |
| Cao | Dữ liệu nhạy cảm/quy mô lớn, liên kết hồ sơ, quyền rộng, bên nhận phức tạp | Đánh giá sâu privacy/security/legal, PIA/DPIA khi phù hợp, điều kiện bắt buộc và giám sát sát |
| Chưa xác định | Vendor không minh bạch về dữ liệu hoặc subprocessor | Không tự xếp “thấp”; yêu cầu làm rõ trước phê duyệt |

Đây là **khung quản trị ví dụ**, không phải quy tắc pháp lý chung. Mức rủi ro của vendor không chỉ dựa trên danh tiếng hoặc quy mô công ty. Một công ty công nghệ lớn vẫn có thể là lựa chọn không phù hợp với một mục đích đặc biệt.

## 8. Lập bản đồ luồng dữ liệu end-to-end

Đánh giá phải biết dữ liệu thực sự rời hệ thống nào, qua kết nối nào, có lưu ở đâu và ai có quyền xem.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as Sản phẩm của tổ chức
    participant G as Gateway/Integration
    participant V as Nhà cung cấp chính
    participant S as Subprocessor
    participant L as Log/Backup của vendor

    U->>A: Dùng chức năng
    A->>G: Sự kiện/dữ liệu đã giảm theo mục đích
    G->>G: Kiểm tra quyền, mục đích, allowlist
    G->>V: Chỉ trường đã được phê duyệt
    V->>L: Có thể tạo log và backup theo chính sách
    opt Có subprocessor được phép
        V->>S: Tập dữ liệu cần để thực hiện dịch vụ
    end
    Note over G,S: Cần kiểm tra cấu hình thực, TTL, mục đích, quốc gia và bên nhận
    V-->>G: Kết quả tối thiểu cần thiết
    G-->>A: Kết quả cho tác vụ
```

### Câu hỏi theo từng điểm xử lý

- **Ứng dụng nguồn:** Có đang gửi toàn bộ object hoặc trường ẩn trong UI không?
- **API/gateway:** Có lọc PII, secret, URL query và header trước khi gửi không?
- **Nhà cung cấp:** Dữ liệu vào nào được lưu; có tự thu IP, browser metadata hoặc tạo mã định danh không?
- **Log và support:** Payload hoặc screenshot có thể bị chuyển vào ticket, APM, crash report không?
- **Subprocessor:** Có ai tiếp tục xử lý hoặc truy cập hỗ trợ từ xa không?
- **Backup/export:** Dữ liệu tồn tại bao lâu, được khôi phục như thế nào và xóa ra sao?
- **Output:** Kết quả xử lý có đưa dữ liệu cá nhân vào người nhận không có quyền hay không?
- **Offboarding:** Có cách lấy lại và xóa dữ liệu trong tất cả hệ thống thuộc trách nhiệm vendor không?

**Server-side proxy không tự động giảm chia sẻ.** Nó chỉ giúp bảo vệ nếu cấu hình thực sự lọc trường, giới hạn mục đích, kiểm tra quyền và ngăn những dữ liệu không cần thiết đi tiếp.

## 9. Đánh giá tính cần thiết và giảm thu thập trước khi xem hợp đồng

Rà soát tốt bắt đầu bằng câu hỏi “Có cần đưa dữ liệu này cho bên ngoài không?”, thay vì mặc định rằng mọi dữ liệu sẽ được gửi rồi tìm cách mã hóa.

| Nhu cầu | Lựa chọn ít dữ liệu hơn |
| --- | --- |
| Đếm người sử dụng tính năng | Thống kê tổng hợp thay vì từng hồ sơ có tên/email |
| Gửi email giao dịch | Chỉ địa chỉ nhận, loại mẫu và tham số tối thiểu, không toàn bộ profile |
| Tính ETA giao hàng | Chỉ tọa độ/thông tin đơn cần thiết trong thời gian thích hợp |
| Hỗ trợ khách hàng | Ticket ID và trường liên quan, không xuất cả lịch sử giao dịch |
| Phân tích lỗi | Mã lỗi, phiên bản app và metadata kỹ thuật đã lọc PII |
| Chống gian lận | Tín hiệu theo mục đích, không mở toàn bộ hồ sơ cho mọi vendor |
| Tích hợp AI tạo tóm tắt | Ẩn/loại dữ liệu cá nhân không cần trong prompt, giới hạn output |
| Phát hành thông báo | Token đích và nội dung phù hợp, hạn chế chi tiết trên màn hình khóa |

### Ba biện pháp thường bị hiểu sai

- **Mã hóa đường truyền** bảo vệ dữ liệu trên đường đi nhưng nhà cung cấp sau giải mã vẫn nhìn thấy thông tin được gửi.
- **Băm email** không mặc nhiên làm dữ liệu vô danh; nếu hash dùng để ghép hồ sơ hoặc liên kết hành vi, đó vẫn có thể là dữ liệu cá nhân.
- **Ẩn trường trên giao diện** không loại trường khỏi JSON, log, SDK hoặc request gửi vendor.

Hãy lập **data field allowlist** theo use case và kiểm thử payload thực tế. Việc thêm trường mới vào schema hoặc đổi SDK phải được xem là một thay đổi có thể mở rộng phạm vi chia sẻ, ngay cả khi API vẫn tương thích về kỹ thuật.

## 10. Bộ câu hỏi due diligence về quyền riêng tư

Questionnaire có giá trị khi câu hỏi yêu cầu **mô tả cụ thể và bằng chứng**, không chỉ chọn Yes/No.

### 10.1. Mục đích và vai trò

1. Nhà cung cấp xử lý những trường dữ liệu nào và phục vụ mục đích cụ thể nào?
2. Vendor quyết định độc lập mục đích nào, nếu có?
3. Vendor có được dùng dữ liệu cho quảng cáo, cải thiện dịch vụ, huấn luyện mô hình hoặc kết hợp dữ liệu giữa khách hàng không?
4. Những nhóm chủ thể nào có dữ liệu trong dịch vụ? Có trẻ em hoặc dữ liệu nhạy cảm không?
5. Ai quyết định thay đổi loại dữ liệu, retention, bộ xử lý phụ và nơi lưu?
6. Có cơ chế ngăn nhân sự vendor dùng dữ liệu ngoài công việc được ủy quyền không?

### 10.2. Dữ liệu, lưu giữ và xóa

7. Dữ liệu được nhận trực tiếp, tạo ra hoặc suy luận thêm ở những nơi nào?
8. Bản chính, cache, log, backup, support case, crash report lưu bao lâu?
9. Có cấu hình retention theo tenant/khách hàng không; mặc định là gì?
10. Xóa theo yêu cầu có áp dụng cho dữ liệu gốc, index, bản xuất, bản sao bên xử lý phụ và backup theo chính sách không?
11. Thời điểm xóa được xác nhận bằng cách nào? Có ngoại lệ lưu giữ bắt buộc nào?
12. Sau termination, dữ liệu được trả lại/xóa khi nào và dạng chứng cứ gì được cung cấp?

### 10.3. Truy cập và chia sẻ

13. Ai có quyền truy cập dữ liệu gốc: nhân viên hỗ trợ, kỹ sư vận hành, nhà thầu, đối tác?
14. Có RBAC/ABAC, least privilege, MFA, JIT/just-in-time và audit truy cập không?
15. Vendor có thể xuất toàn bộ dữ liệu hoặc truy cập cross-tenant không? Kiểm soát ngăn lộ chéo tenant là gì?
16. Có danh mục subprocessor, vị trí xử lý, mục đích và cơ chế thông báo thay đổi không?
17. Khi hỗ trợ kỹ thuật từ xa, nhân sự ở địa điểm khác có thể xem dữ liệu và log không?
18. Dữ liệu có được chia sẻ tiếp cho bên độc lập hoặc dùng cho mục đích bên nhận tự quyết định không?

### 10.4. An ninh và kiểm soát sự cố

19. Dữ liệu khi truyền và khi lưu được bảo vệ ra sao; khóa được quản lý thế nào?
20. Có cơ chế phát hiện truy cập trái phép, sửa đổi sai, mất hoặc không thể truy cập dữ liệu không?
21. Vendor có nhật ký sự cố, diễn tập ứng phó và quy trình thông báo cho khách hàng không?
22. Thời điểm vendor thông báo, nội dung tối thiểu và cơ chế cập nhật bổ sung được quy định thế nào?
23. Có chứng cứ kiểm thử, audit độc lập, báo cáo lỗ hổng hoặc chương trình xử lý phát hiện không?
24. Có kiểm soát hệ thống backup/restore và chống hồi sinh dữ liệu đã xóa không?

### 10.5. Quyền của chủ thể và pháp lý

25. Vendor hỗ trợ xuất, sửa, xóa, hạn chế hoặc các quyền khác như thế nào, theo nghĩa vụ áp dụng?
26. Có API/quy trình hỗ trợ yêu cầu chủ thể trong thời hạn tổ chức cần không?
27. Điều kiện chuyển dữ liệu quốc tế được xác định và tài liệu hóa ra sao?
28. Có thể kiểm tra DPA, quy định ngành, yêu cầu về dữ liệu và quyền audit phù hợp không?
29. Ai chịu trách nhiệm khi subprocessor xảy ra sự cố hoặc không đáp ứng xóa dữ liệu?
30. Nhà cung cấp có thông báo kịp thay đổi chính sách, mục đích, nơi lưu và nhà thầu phụ không?

### 10.6. Kiểm chứng vận hành

31. Tổ chức có quyền nhìn thấy cấu hình và danh sách trường thực sự được nhận không?
32. Vendor có hỗ trợ chạy bài test yêu cầu xóa, thu hồi token hoặc truy vấn quyền không?
33. Có cách tách môi trường test/production và tenant dữ liệu của khách hàng không?
34. Những kiểm soát nào được bật mặc định, những kiểm soát nào khách hàng phải tự bật?
35. Khi vendor không cung cấp một bằng chứng, có cơ chế giải thích, chứng cứ thay thế và ngoại lệ được phê duyệt không?

**Không cần áp dụng nguyên xi toàn bộ câu hỏi cho mọi nhà cung cấp.** Tùy mức rủi ro, nên chọn nhóm câu hỏi phù hợp và yêu cầu thêm bằng chứng ở lĩnh vực tác động cao.

## 11. Đánh giá bằng chứng: “có chứng chỉ” chưa phải kết thúc review

Nhà cung cấp có thể gửi báo cáo đánh giá độc lập, chứng chỉ, whitepaper an ninh, mô tả hạ tầng, DPA hoặc câu trả lời questionnaire. Cần đánh giá **phạm vi, thời điểm, điểm ngoại lệ và quan hệ với dịch vụ thực sự mua**.

| Loại bằng chứng | Điều có thể xác minh | Giới hạn cần nhớ |
| --- | --- | --- |
| Chứng chỉ ISO/đánh giá an ninh | Hệ thống quản lý hoặc phạm vi kiểm soát được đánh giá | Chỉ có giá trị trong scope chứng nhận, không bảo đảm mọi luồng dữ liệu phù hợp |
| Báo cáo SOC 2 hoặc báo cáo kiểm toán khác | Kiểm soát được thử nghiệm theo kỳ/phạm vi cụ thể | Cần xem scope, kỳ, ngoại lệ, bridge letter nếu cần và phần trách nhiệm khách hàng |
| DPA/điều khoản xử lý | Ràng buộc và phân chia trách nhiệm | Hợp đồng không chứng minh biện pháp thực tế được triển khai |
| Danh mục subprocessor | Các bên được công bố, vai trò và địa điểm | Có thể thay đổi; cần cơ chế cập nhật và kiểm chứng |
| Mô tả kiến trúc/data flow | Luồng, hệ thống và kho dữ liệu | Cần so với tích hợp và payload thực |
| Kết quả kiểm thử độc lập | Một số điểm kiểm soát đã được kiểm | Có thể không bao phủ tính năng đang dùng hoặc cấu hình tenant của tổ chức |
| Demo xóa dữ liệu/API test | Hành vi kỹ thuật cụ thể trong môi trường thử | Phải kiểm tra backup, log, bản sao và cam kết vận hành |
| Chính sách nội bộ | Sự tồn tại của quy trình | Cần chứng cứ thực thi, người chịu trách nhiệm và cập nhật |

### Kiểm tra chứng cứ theo sáu câu hỏi

1. **Phù hợp dịch vụ không?** Báo cáo cloud hosting không chứng minh module AI mới nhất có cùng kiểm soát.
2. **Phù hợp thời kỳ không?** Một báo cáo cũ có thể không phản ánh thay đổi kiến trúc.
3. **Có ngoại lệ không?** Vendor đã khắc phục và kiểm chứng các phát hiện chưa?
4. **Ai chịu trách nhiệm cấu hình?** Nhà cung cấp có thể cung cấp tính năng mã hóa/retention, nhưng khách hàng phải bật.
5. **Có chứng cứ ngoài tự tuyên bố không?** Log, kết quả test, audit hoặc báo cáo độc lập có hỗ trợ?
6. **Có thể chia sẻ chứng cứ an toàn không?** Báo cáo audit chứa dữ liệu nhạy cảm và điều kiện bảo mật; lưu ở kho phân quyền, không phát tán công khai.

**Chứng nhận không thay thế việc kiểm tra quyền riêng tư của cách tổ chức sử dụng sản phẩm.** Một SDK có thể vận hành an toàn về hạ tầng nhưng vẫn không phù hợp nếu thu thập sự kiện quảng cáo khi người dùng đã từ chối mục đích này.

## 12. Điều khoản hợp đồng và DPA cần kiểm tra

**Data Processing Agreement (DPA)** hoặc bộ điều khoản xử lý dữ liệu là công cụ quan trọng để quy định việc xử lý và nghĩa vụ giữa các bên, khi phù hợp với vai trò pháp lý và khuôn khổ áp dụng. Tên gọi và cấu trúc hợp đồng không phải lúc nào cũng giống nhau.

### Những nhóm điều khoản cần xem xét

| Nhóm điều khoản | Nội dung cần rõ |
| --- | --- |
| Đối tượng, thời hạn, tính chất xử lý | Dịch vụ nào, hoạt động nào, nhóm dữ liệu/chủ thể nào |
| Mục đích và chỉ dẫn | Chỉ xử lý cho mục đích đã phê duyệt; hạn chế sử dụng thứ cấp khi áp dụng |
| Bảo mật và quyền truy cập | Phân quyền nhân sự, bảo mật nghĩa vụ, các biện pháp kỹ thuật/tổ chức |
| Subprocessor | Điều kiện sử dụng, thông báo/thay đổi và trách nhiệm liên quan |
| Vị trí và chuyển dữ liệu | Địa điểm xử lý, truy cập từ xa, cơ chế chuyển phù hợp |
| Hỗ trợ quyền của chủ thể | Đầu mối, định dạng, thời gian, cách xuất/sửa/xóa |
| Sự cố dữ liệu | Nghĩa vụ báo tin, thông tin cung cấp, hợp tác điều tra, bằng chứng |
| Audit/đánh giá | Quyền tiếp cận chứng cứ và cơ chế kiểm tra hợp lý, giới hạn bảo mật |
| Lưu giữ/kết thúc hợp đồng | Trả lại dữ liệu, xóa, ngoại lệ hợp pháp, xác nhận và backup |
| Thay đổi dịch vụ | Khi thay policy, SDK, subprocessor, nơi lưu hoặc loại dữ liệu |
| Trách nhiệm và xử lý vi phạm | Quy trình khắc phục, rủi ro, chi phí và cơ chế tranh chấp theo hợp đồng |
| Quy định riêng ngành/khu vực | Điều khoản bắt buộc theo luật điều chỉnh cụ thể |

### Không dùng “bảo mật tuyệt đối” như một kiểm soát

Những câu như “nhà cung cấp cam kết bảo vệ dữ liệu bằng mọi biện pháp thích hợp” thường chưa đủ để đánh giá cách thực thi. Cần mô tả hoặc dẫn chiếu **kiểm soát cụ thể**, cách chứng minh, quyền phản hồi khi phát hiện sai lệch và điều kiện thay đổi.

### Nghĩa vụ pháp lý cần kiểm tra tại thời điểm triển khai

Luật bảo vệ dữ liệu, luật ngành và nghĩa vụ thông báo/chuyển dữ liệu có thể thay đổi. Ở Việt Nam cũng như các quốc gia khác, tổ chức phải xác định **văn bản hiện hành, vai trò các bên, nhóm dữ liệu, nơi xử lý và hoạt động liên quan** trước khi kết luận hợp đồng/đánh giá đã đủ. Không tự động áp dụng một mẫu GDPR hoặc một hợp đồng quốc tế khác cho mọi hoạt động tại Việt Nam.

**Rà soát pháp lý và quyền riêng tư nên do người có trách nhiệm xác nhận.** Bài học này giải thích quy trình, không đặt ra một bộ điều khoản thay thế tư vấn pháp lý cho từng hợp đồng cụ thể.

## 13. Subprocessor và bên xử lý phụ: quản lý chuỗi chứ không chỉ nhà cung cấp trực tiếp

Một SaaS có thể sử dụng cloud, email, logging, đội hỗ trợ thuê ngoài, dịch vụ phát hiện gian lận hoặc AI. Mỗi bên có thể nhận hoặc có khả năng truy cập một phần dữ liệu.

### Những câu hỏi bắt buộc làm rõ

- Có danh mục subprocessor chính thức không? Tên pháp nhân, mục đích, quốc gia và loại dữ liệu của từng bên là gì?
- Bên nào xử lý dữ liệu thật, bên nào chỉ cung cấp hạ tầng không truy cập plaintext trong thiết kế thông thường?
- Khi vendor thay hoặc thêm bên xử lý phụ, tổ chức được thông báo và có quyền xử lý phản đối/thay đổi theo điều khoản nào?
- Những nghĩa vụ của nhà cung cấp chính có được chuyển tiếp phù hợp cho subprocessor không?
- Vendor có đánh giá và audit chuỗi cung ứng của họ không?
- Khi bên xử lý phụ xảy ra sự cố, quy trình thông tin và trách nhiệm thuộc về ai?
- Khi yêu cầu xóa hoặc kết thúc hợp tác, việc xóa có đi đến các bên phụ, log và backup không?

**Không nên chỉ xem tên quốc gia của trung tâm dữ liệu chính.** Một dịch vụ có thể lưu dữ liệu ở một region nhưng nhân sự hỗ trợ ở quốc gia khác truy cập từ xa, log gửi đến region khác hoặc backup được xử lý ở địa điểm bổ sung. Đánh giá cần dựa trên **luồng truy cập và xử lý thực tế**.

### Ví dụ rủi ro

Nhà cung cấp ticketing chính tuyên bố “dữ liệu được lưu tại khu vực A”, nhưng dùng hệ thống hỗ trợ AI của bên phụ để phân tích nội dung ticket. Nếu ticket chứa hồ sơ khách hàng, luồng AI có thể bổ sung mục đích, địa điểm và retention mà đánh giá ban đầu không xem xét. Cần xác minh dữ liệu đầu vào, điều khoản sử dụng cho model improvement, bản ghi log, khả năng tắt tính năng và quyền xóa.

## 14. Chuyển dữ liệu xuyên biên giới và vị trí xử lý

**Data residency** (dữ liệu lưu tại khu vực nào) chỉ là một phần của câu hỏi. Đối với chuyển dữ liệu quốc tế, còn phải xét truy cập từ xa, sao lưu, replication, support, hệ thống theo dõi, bên xử lý phụ và mục đích sử dụng.

| Tình huống | Điều cần kiểm tra |
| --- | --- |
| Database lưu trong nước nhưng support truy cập từ nước ngoài | Quyền truy cập, loại dữ liệu, địa điểm thực tế và nghĩa vụ áp dụng |
| Dữ liệu lưu ở một cloud region | Backup, log, DR, export và subprocessor có cùng phạm vi không |
| Dịch vụ AI tạo output từ prompt có PII | Nơi xử lý prompt, log, huấn luyện, thời hạn, bên nhận |
| Vendor chuyển dữ liệu sang bên nhận khác | Vai trò bên nhận, cơ chế hợp pháp và điều kiện trong hợp đồng |
| Thay region khi gia hạn | Có cần review lại pháp lý, retention, backup và luồng dữ liệu không |

Một khuôn khổ pháp luật có thể yêu cầu điều kiện, tài liệu, cơ chế chuyển hoặc đánh giá tác động riêng. **Không giả định mọi luồng xuyên biên giới bị cấm hoặc mặc nhiên được phép**; đánh giá dựa trên hoạt động thực tế và quy định có hiệu lực.

Trong hồ sơ vendor, nên ghi riêng:

1. Nơi lưu dữ liệu chính.
2. Nơi lưu bản sao, backup, log và hệ thống DR.
3. Nơi có nhân sự/nhà thầu được phép truy cập.
4. Quốc gia của subprocessor và bên nhận độc lập.
5. Cơ chế pháp lý và tài liệu tương ứng đã được đánh giá.
6. Trigger thông báo nếu nơi xử lý hoặc cơ chế thay đổi.

## 15. Quyền truy cập, bảo mật và audit của vendor

Vendor có thể xử lý dữ liệu hợp lệ nhưng kiểm soát nội bộ yếu, khiến rủi ro đối với cá nhân tăng cao. Một đánh giá sâu cần hỏi về:

### 15.1. Danh tính và phân quyền

- Có phân tách customer tenant, nhân sự support, quản trị hạ tầng và người dùng cuối không?
- Có MFA cho tài khoản đặc quyền, nguyên tắc least privilege, JIT và kiểm tra quyền định kỳ không?
- Tài khoản service/API có scope giới hạn và cơ chế quay vòng/thu hồi khóa không?
- Có audit khi nhân viên vendor truy cập hoặc export dữ liệu khách hàng không?
- Có quy trình cấp và thu hồi quyền nhân viên nghỉ việc, chuyển bộ phận, nhà thầu hết hợp đồng không?
- Có bảo vệ khỏi việc nhân viên vendor xem dữ liệu khi không có ticket/mục đích được phép không?

### 15.2. Hạ tầng, ứng dụng và vòng đời phát triển

- Mã hóa khi truyền/lưu và key management.
- Tách môi trường test/production, chính sách dùng dữ liệu sản xuất trong test.
- Kiểm thử phân quyền đối tượng/trường, ngăn truy cập chéo tenant.
- Quy trình cập nhật, xử lý lỗ hổng và kiểm thử bảo mật.
- Logging/monitoring có kiểm soát PII và quyền xem log.
- Backup, restore, DR và bảo vệ dữ liệu đã xóa.
- Kế hoạch ứng phó sự cố và diễn tập phục hồi.

### 15.3. Shared responsibility

Với dịch vụ cloud/SaaS, **nhà cung cấp có thể bảo vệ hạ tầng nhưng khách hàng phải cấu hình đúng quyền, dữ liệu và retention**. Ví dụ:

| Hạng mục | Vendor có thể chịu trách nhiệm | Tổ chức sử dụng có thể chịu trách nhiệm |
| --- | --- | --- |
| An ninh hạ tầng cloud | Vận hành cơ sở và lớp nền được cam kết | Chọn đúng dịch vụ/region và cấu hình workload |
| Dữ liệu gửi vào SDK | Thực thi theo tài liệu/hợp đồng | Chỉ gửi trường phù hợp và có cơ sở xử lý |
| Quyền người dùng SaaS | Cung cấp cơ chế role, audit, MFA | Cấp role thực tế, kiểm tra định kỳ, quản trị nhân sự |
| Retention | Cung cấp TTL/xóa theo khả năng sản phẩm | Cấu hình TTL đúng mục đích và xác minh kết quả |
| Yêu cầu chủ thể | API/quy trình hỗ trợ | Xác minh người yêu cầu, điều phối và theo dõi |
| Sự cố | Phát hiện/báo cáo trong phạm vi cam kết | Đánh giá tác động và nghĩa vụ của mình theo pháp luật |

Trách nhiệm cuối cùng phụ thuộc mô hình pháp lý và hợp đồng, không nên coi bảng minh họa là phân định trách nhiệm cố định.

## 16. Quyền của chủ thể dữ liệu và tính minh bạch

Bên nhận có thể làm phức tạp việc đáp ứng quyền truy cập, chỉnh sửa, xóa, hạn chế hoặc các quyền khác theo pháp luật áp dụng. Rà soát phải xem **quy trình thực tế** chứ không chỉ câu “we support GDPR/privacy rights”.

### Test theo các kịch bản

| Yêu cầu | Điều phải xác minh với vendor |
| --- | --- |
| Truy cập dữ liệu | Có thể lấy đúng tập dữ liệu liên quan, không trộn dữ liệu người khác |
| Chỉnh sửa | Dữ liệu được cập nhật ở nguồn/bản sao liên quan, tránh đồng bộ bản cũ trở lại |
| Xóa hợp lệ | Có cơ chế xóa bản gốc, index, cache, bản xuất và bên phụ theo phạm vi/ngoại lệ phù hợp |
| Rút đồng ý khi là căn cứ áp dụng | Ngừng luồng xử lý theo mục đích liên quan; xử lý dữ liệu trước đó theo nghĩa vụ |
| Hạn chế/phản đối | Có khả năng dừng hoặc giới hạn sử dụng phù hợp, không chỉ ẩn UI |
| Xuất dữ liệu | Định dạng, kênh chuyển và xác minh người nhận phù hợp |
| Khiếu nại/hỏi thông tin | Có đầu mối hỗ trợ và thời gian phản hồi khả thi |

### Trường hợp khó: xóa dữ liệu trong backup

Nhà cung cấp có thể có bản sao lưu bất biến hoặc backup theo chu kỳ. Không được mặc nhiên kết luận việc xóa trên cơ sở dữ liệu hoạt động đã xử lý mọi bản sao. Cần hiểu thời hạn giữ backup, quyền truy cập, khả năng khôi phục và cách ngăn dữ liệu đã xóa bị **hồi sinh** sau restore. Nếu có dữ liệu phải giữ vì nghĩa vụ hợp pháp, phải giới hạn mục đích, người truy cập và thời hạn thích hợp.

### Minh bạch

Khi luật yêu cầu thông báo về mục đích, bên nhận, nhóm bên nhận hoặc chuyển dữ liệu, tổ chức cần cập nhật thông báo quyền riêng tư và giao diện lựa chọn phù hợp. Việc đưa vendor vào một danh sách nội bộ **không tự hoàn thành nghĩa vụ minh bạch với chủ thể**.

Không dùng câu “dữ liệu được mã hóa” như lời giải thích thay cho việc nêu mục đích chia sẻ. Người dùng quan tâm cả **ai nhận, để làm gì, bao lâu và cách kiểm soát**.

## 17. Sự cố dữ liệu: vendor phải giúp tổ chức ứng phó như thế nào?

Khi bên nhận phát hiện truy cập trái phép, sửa dữ liệu, tiết lộ, phá hủy hoặc mất khả năng truy cập dữ liệu cá nhân, tổ chức cần đủ thông tin để đánh giá tác động, cô lập sự cố và xem xét nghĩa vụ thông báo.

### Nội dung cần có trong thỏa thuận và playbook

1. Đầu mối liên lạc khẩn cấp có khả năng hoạt động ngoài giờ khi phù hợp.
2. Điều kiện kích hoạt và **thời hạn thông báo theo luật/hợp đồng áp dụng**, không dùng mốc truyền miệng chung.
3. Nội dung sơ bộ: thời điểm biết, hệ thống/dữ liệu có thể ảnh hưởng, phạm vi, trạng thái containment.
4. Quy trình cung cấp cập nhật khi điều tra chưa hoàn tất; phân biệt đã xác nhận/chưa rõ.
5. Cơ chế bảo toàn bằng chứng, log, audit, không làm lộ thêm dữ liệu trong quá trình phối hợp.
6. Hợp tác xác định chủ thể, bản ghi, địa điểm, subprocessor và các luồng liên quan.
7. Các biện pháp giảm rủi ro, thu hồi credential, sửa quyền, khôi phục tính toàn vẹn/sẵn có.
8. Quy tắc truyền thông với cơ quan có thẩm quyền và chủ thể, theo vai trò mỗi bên.
9. Báo cáo nguyên nhân gốc, hiệu quả bản sửa và lịch trình ngăn tái diễn.
10. Xác nhận xóa/thu hồi những bản sao được tạo hoặc xuất trong quá trình khắc phục, theo nghĩa vụ phù hợp.

**Không nên yêu cầu vendor cam kết rằng “mọi sự cố đều được giải quyết trong một ngày” nếu chưa xác định thế nào là giải quyết.** Cần tách phát hiện, thông báo sơ bộ, containment, điều tra và phục hồi.

### Tình huống: lộ token API đối tác

Tổ chức phát hiện token tích hợp CRM bị lộ. Cần xác định scope token, dữ liệu mà token có thể đọc/xuất, log truy cập, thời điểm, giới hạn rate, nơi token được sử dụng và cơ chế thu hồi. Vendor có thể cần hỗ trợ export audit logs và xác nhận token cũ không còn dùng được. Đổi token **chưa đủ** nếu đã có file xuất hoặc dữ liệu đã sao chép trước đó.

## 18. Kiểm thử và xác minh một tích hợp trước go-live

Một vendor có hợp đồng đầy đủ nhưng cấu hình tích hợp sai vẫn có thể gây lộ dữ liệu. Trước khi dùng dữ liệu thật, cần kiểm thử thực tế.

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Gửi sự kiện analytics với URL chứa email thử | Payload sang vendor không có email/secret không cần thiết |
| User từ chối mục đích marketing cần đồng ý | Không kích hoạt request/SDK tương ứng trước điều kiện được phép |
| Tài khoản API chỉ có quyền gửi sự kiện | Không gọi được endpoint export danh sách khách |
| Vendor SDK bổ sung metadata mặc định | Phát hiện và xử lý các trường không nằm trong allowlist |
| Tài khoản support vendor không được cấp quyền | Không xem dữ liệu gốc của tenant |
| Tạo yêu cầu xóa dữ liệu test | Xác minh quá trình xóa và trạng thái phản hồi |
| Thu hồi API key/token | Token không còn truy cập được theo thiết kế |
| Đổi cấu hình region | Được phát hiện và kích hoạt review khi thuộc trigger |
| Log và crash report chứa dữ liệu thử | Không lưu body nhạy cảm ngoài mục đích và quyền được duyệt |
| File xuất được tạo | Chỉ đúng bản ghi/trường, có TTL, audit và quyền tải phù hợp |
| Gỡ tích hợp | Không còn luồng gửi dữ liệu, webhook/retry queue không tự kích hoạt lại |
| Khôi phục backup theo kịch bản thử | Dữ liệu đã xóa không được mở lại trái chính sách |

### Ví dụ allowlist sự kiện

Thay vì gửi toàn bộ object đơn hàng, một sự kiện được phê duyệt có thể là:

```json
{
  "event_name": "checkout_completed",
  "schema_version": 1,
  "channel": "mobile",
  "order_total_bucket": "200k-500k",
  "event_day": "2026-11-30"
}
```

Đây là ví dụ giảm mức chi tiết, **không đủ để khẳng định dữ liệu hoàn toàn vô danh** nếu còn metadata mạng, cookie, session hoặc vendor kết hợp được với nguồn khác. Cần xác minh cả request thực sự đến vendor, headers, IP, SDK auto-collection và những trường do backend gửi sau đó.

### Mã giả kiểm soát chia sẻ

```text
publish_to_vendor(event, identity, context):
    vendor = registry.lookup(event.destination)
    assert vendor.approval_status == "approved"
    assert vendor.contract_is_current()
    assert current_processing_purpose_is_permitted(identity, context, event.purpose)
    assert vendor_allowed_for_purpose(vendor, event.purpose)
    payload = allowlist_and_validate(event, vendor.approved_schema)
    assert payload_size_within_limit(payload)
    send_over_authorized_channel(vendor, payload)
    record_minimal_audit_metadata(vendor.id, event.type, event.purpose)
```

Đây là mã giả mô tả **nguyên tắc kiểm soát**. Những điều kiện áp dụng theo luật, hợp đồng và thiết kế thực tế; không giả định mọi mục đích đều dựa vào đồng ý. Với SDK chạy trực tiếp trong trình duyệt/mobile, một bộ lọc ở backend không thể kiểm soát những gì SDK tự thu; phải kiểm tra ở cả client và vendor.

## 19. Phê duyệt, ngoại lệ và rủi ro còn lại

Một báo cáo review cần đưa ra **quyết định rõ ràng** và điều kiện kèm theo, không chỉ một điểm số tổng.

| Quyết định | Khi có thể phù hợp | Điều kiện cần ghi |
| --- | --- | --- |
| Approved | Phạm vi, hợp đồng và kiểm soát đã đủ theo mức rủi ro | Tập dữ liệu/mục đích, cấu hình, ngày review |
| Approved with conditions | Có khoảng trống có thể kiểm soát trước hoặc trong giai đoạn giới hạn | Điều kiện bắt buộc, owner, thời hạn, cách kiểm chứng |
| Pending | Chưa đủ bằng chứng hoặc điều khoản quan trọng | Những điểm chưa rõ, ai cung cấp, không mở rộng dữ liệu thật |
| Rejected | Rủi ro không chấp nhận được hoặc không đáp ứng nghĩa vụ | Căn cứ và phương án thay thế |
| Exception | Có rủi ro còn lại được người có thẩm quyền xem xét trong phạm vi được phép | Mục đích, giới hạn, thời hạn, kiểm soát thay thế, phê duyệt |

**Ngoại lệ nội bộ không thể làm hợp pháp hoạt động trái quy định bắt buộc.** Nếu không có cơ sở xử lý, điều kiện chuyển dữ liệu hoặc quyền sử dụng dữ liệu phù hợp, không thể “chấp nhận rủi ro” để bỏ qua nghĩa vụ.

### Risk register minh họa

| ID | Kịch bản rủi ro | Tác động | Biện pháp | Owner | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| V-01 | SDK gửi đầy đủ URL chứa email cho vendor | Liên kết danh tính, chia sẻ vượt mục đích | Loại PII khỏi URL/event, kiểm thử network | Web team | Planned |
| V-02 | Subprocessor AI có thể dùng ticket cho model improvement | Sử dụng dữ liệu thứ cấp | Tắt tính năng, điều khoản rõ, kiểm chứng | Privacy + Vendor owner | Under review |
| V-03 | API key vendor có quyền export rộng | Rò rỉ hàng loạt khi key lộ | Scope tối thiểu, rotation, audit | Security | Implemented |
| V-04 | Xóa dữ liệu ở production nhưng backup giữ không rõ hạn | Rủi ro lưu quá thời hạn và hồi sinh | Xác định TTL, restore test, hợp đồng | Vendor owner | Pending evidence |
| V-05 | Data residency được tuyên bố nhưng hỗ trợ từ xa chưa rõ | Rủi ro chuyển/truy cập ngoài phạm vi | Làm rõ nơi truy cập, legal review | Legal + IT | Open |

Đánh giá rủi ro sau kiểm soát phải tách **planned**, **implemented** và **verified**. Không hạ điểm rủi ro chỉ vì vendor hứa sẽ sửa hoặc đã mở ticket.

### Mẫu quyết định dạng YAML

```yaml
vendor_review:
  id: VENDOR-PRIV-EXAMPLE-006
  vendor: "Example Analytics Provider"
  owner: "Product Analytics"
  service: "Event analytics"
  purposes:
    - "Thống kê tỷ lệ lỗi và hoàn tất quy trình"
  data_categories:
    - "Sự kiện sản phẩm được allowlist"
  risk_tier: high
  role_mapping_status: verified
  subprocessor_list_status: pending_review
  legal_transfer_assessment: pending
  evidence:
    security_report: received_in_scope
    data_flow: verified_with_test_payload
    deletion_test: planned
  risks:
    - id: V-01
      status: mitigation_planned
    - id: V-04
      status: evidence_missing
  decision:
    status: pending
    conditions:
      - "Hoàn thành xác minh subprocessor và nơi xử lý"
      - "Xác nhận điều kiện chuyển dữ liệu khi áp dụng"
      - "Kiểm chứng xóa dữ liệu và giới hạn trường gửi"
    approver: null
    production_personal_data_enabled: false
  review_trigger:
    - "Thêm subprocessor"
    - "Thay đổi dữ liệu/mục đích"
    - "Incident hoặc gia hạn hợp đồng"
```

Mẫu chỉ để minh họa tài liệu quản trị; không phải schema pháp lý bắt buộc hoặc kết quả đánh giá vendor có thật.

## 20. Theo dõi định kỳ và sự kiện kích hoạt đánh giá lại

Mức độ rủi ro của vendor có thể thay đổi khi sản phẩm thêm tính năng, nhân sự thay đổi, nhà cung cấp dùng subprocessor khác hoặc tổ chức mở rộng mục đích.

### Trigger thường gặp

- Vendor thêm SDK, API, tính năng AI, tự động phân loại hoặc theo dõi người dùng.
- Thay đổi điều khoản về sử dụng dữ liệu, huấn luyện mô hình, quảng cáo hoặc quyền chuyển tiếp.
- Thêm/đổi subprocessor hoặc nơi xử lý/truy cập hỗ trợ.
- Tăng loại dữ liệu, độ nhạy cảm, số chủ thể hoặc quyền export.
- Tăng retention hoặc xuất hiện bản sao mới trong log/backup.
- Hết hạn chứng chỉ/báo cáo kiểm toán, phát sinh ngoại lệ trọng yếu.
- Sự cố an ninh, báo cáo từ khách hàng hoặc kết quả kiểm thử thất bại.
- Gia hạn hợp đồng, tăng phạm vi hoặc chuyển sản phẩm sang nền tảng khác.
- Thay đổi pháp luật hoặc yêu cầu ngành có tác động đến hoạt động xử lý.
- Nhà cung cấp thay chủ sở hữu pháp nhân, mua bán/sáp nhập làm thay đổi dữ liệu và hợp đồng.

### Cách tổ chức monitoring

| Hoạt động | Nhóm cần phối hợp | Bằng chứng |
| --- | --- | --- |
| Review định kỳ theo tier | Vendor owner + Privacy/Security | Hồ sơ vendor, phát hiện, quyết định mới |
| Đối chiếu danh sách subprocessor | Privacy/Legal/Procurement | Danh sách phiên bản và thay đổi |
| Kiểm tra cấu hình tích hợp | Engineering + Security | Test payload, scope token, TTL và log |
| Kiểm tra quyền/retention | System owner + Vendor | Kết quả audit, export/xóa thử |
| Theo dõi sự cố/báo cáo mới | Incident response + Vendor owner | Ticket, thông báo và hành động |
| Kiểm tra rủi ro còn lại | Risk owner + approver | Chứng cứ biện pháp, điều kiện, ngày đóng |

Không nhất thiết mọi vendor đều review cùng nhịp cố định. **Lịch định kỳ phải dựa trên rủi ro, hợp đồng và nghĩa vụ áp dụng**, nhưng trigger quan trọng phải được xem xét ngay chứ không đợi kỳ sau.

## 21. Audit tại chỗ, audit từ xa và cách chọn chứng cứ

Một tổ chức không thể hoặc không cần đến trụ sở mọi vendor. Quyền audit và mức độ chứng cứ cần được thiết kế tương xứng với rủi ro, điều khoản và năng lực thực tế.

- **Document review:** xem báo cáo độc lập, policy, test summary, DPA, phụ lục kỹ thuật, subprocessor.
- **Configuration review:** kiểm tra tenant settings, role, dữ liệu gửi, TTL, vùng lưu, API scope.
- **Remote evidence session:** vendor trình diễn quy trình xóa, export, incident escalation hoặc quyền nhân sự.
- **On-site audit:** trong trường hợp rủi ro cao hoặc theo quyền/hợp đồng, đánh giá sâu quy trình và kiểm soát tại địa điểm.
- **Continuous controls monitoring:** theo dõi cảnh báo cấu hình, thay đổi subprocessor và kỳ hạn bằng chứng.
- **Independent assurance:** sử dụng báo cáo đánh giá độc lập trong phạm vi phù hợp, kết hợp việc kiểm tra các trách nhiệm do khách hàng quản lý.

### Tránh hai cực đoan

**Cực đoan 1: “Không có quyền vào hệ thống vendor thì không audit được.”** Vẫn có thể yêu cầu chứng cứ, diễn giải phạm vi, kết quả thử nghiệm, phỏng vấn, cấu hình tenant và đánh giá độc lập.

**Cực đoan 2: “Có chứng chỉ là không cần xem gì nữa.”** Chứng chỉ có thể không bao gồm tính năng cụ thể, subprocessor mới, cấu hình khách hàng hoặc những mục đích sử dụng thứ cấp.

### Audit findings

Mỗi phát hiện nên ghi:

- Tiêu chí/policy/điều khoản được kiểm tra.
- Phạm vi dữ liệu và hệ thống.
- Bằng chứng và mức tin cậy.
- Tác động tới chủ thể dữ liệu nếu điểm yếu bị lạm dụng.
- Mức ưu tiên, owner, thời hạn và bước khắc phục.
- Điều kiện kiểm chứng đóng phát hiện.
- Liên kết với PIA/DPIA hoặc sự cố nếu phù hợp.

Khi thiếu bằng chứng, ghi **evidence gap**. Đừng tự suy ra “pass” vì không tìm thấy vi phạm, hoặc “fail” nếu nguồn dữ liệu chưa đủ để kết luận; cần trình bày tình trạng chưa xác định và quyết định quản trị tương ứng.

## 22. Kết thúc hợp đồng và xác minh xóa dữ liệu

**Offboarding** là thời điểm rủi ro dễ bị bỏ sót. Tổ chức có thể đã ngừng trả phí nhưng webhook, token, export, tài khoản hỗ trợ hoặc bản sao của nhà cung cấp vẫn còn hiệu lực.

### Quy trình gợi ý

1. Lập danh sách dữ liệu, môi trường, tài khoản và luồng tích hợp cần đóng.
2. Xác định dữ liệu nào cần nhận lại cho mục đích hợp lệ và định dạng xuất phù hợp.
3. Kiểm tra hợp đồng về ngày chấm dứt, thời hạn trả/xóa, bản backup và ngoại lệ lưu giữ.
4. Chặn luồng gửi mới, tắt SDK/tag/webhook, xóa retry queue khi phù hợp.
5. Thu hồi API key, service account, SSO, quyền quản trị và kết nối mạng theo quy trình.
6. Chuyển hoặc export dữ liệu thật sự cần thiết bằng kênh bảo vệ, kiểm tra tính đầy đủ/toàn vẹn.
7. Yêu cầu vendor xóa dữ liệu trong phạm vi kiểm soát và triển khai theo cam kết xuống các bên phụ.
8. Nhận xác nhận xóa, mô tả ngoại lệ/backup còn lại và thời điểm xóa cuối cùng.
9. Kiểm thử không còn endpoint hoặc URL tải được dữ liệu/không còn sự kiện gửi sang vendor.
10. Cập nhật inventory, bản đồ dữ liệu, thông báo quyền riêng tư (khi cần) và lưu chứng cứ theo retention phù hợp.

### Không hứa xóa tuyệt đối khi chưa chứng minh

- Xóa trên giao diện admin chưa chứng minh cache, bản export và log đã bị xóa.
- Xóa file trên storage không bảo đảm bản backup hoặc các bản sao đã gửi cho đối tác biến mất ngay.
- Một số bản ghi có thể phải giữ theo nghĩa vụ hợp lệ nhưng cần giới hạn quyền/mục đích và thời hạn.
- Bên xử lý phụ phải được tính đến theo vai trò và thỏa thuận.

Khi kiểm chứng không đầy đủ, ghi rõ **các bản sao/điều kiện còn lại** và rủi ro tồn đọng. Điều này chính xác hơn đóng ticket bằng một chữ “done”.

## 23. Tình huống A: Lựa chọn nhà cung cấp CRM cho đội chăm sóc khách hàng

### Bối cảnh

Một đội hỗ trợ muốn sử dụng SaaS CRM để lưu tên, email, số điện thoại, nội dung ticket và ghi chú. Nhà cung cấp A có giá tốt, đã công bố báo cáo kiểm toán an ninh, nhưng chưa trả lời rõ về retention của ticket, nơi lưu log hỗ trợ và bên xử lý phụ dùng AI.

### Rà soát nên thực hiện

**Mục đích và dữ liệu:** xác định trường cần để xử lý ticket, tránh đồng bộ lịch sử giao dịch và thông tin nhạy cảm không phục vụ hỗ trợ. Đối với file đính kèm, cân nhắc phân loại và hạn chế loại được phép.

**Vai trò và hợp đồng:** xác định CRM xử lý theo chỉ dẫn nào, có tự dùng ticket cho model improvement hoặc quảng cáo không; làm rõ DPA, subprocessor và quyền audit.

**Kỹ thuật:** kiểm tra role của agent, MFA, export permissions, quyền truy cập support vendor, retention cấu hình, log/backup và khả năng xóa dữ liệu.

**Quyền chủ thể:** chạy thử yêu cầu tìm/xóa ticket bằng dữ liệu tổng hợp; xem có thể đáp ứng đúng người mà không làm lộ người khác không.

**Quyết định:** có thể giữ trạng thái *pending* đến khi vendor làm rõ AI subprocessor và deletion process, hoặc phê duyệt có điều kiện chỉ dùng những tính năng/loại dữ liệu đã xác minh. Không nên đưa dữ liệu khách hàng thật vào CRM để “thử xem thế nào” trước các điều kiện bắt buộc.

## 24. Tình huống B: Nhà cung cấp analytics và quảng cáo

Một nhóm marketing muốn chèn SDK theo dõi lên ứng dụng mobile. Vendor mô tả công nghệ “cookie-less”, nhưng SDK vẫn thu thập ID thiết bị, IP, sự kiện màn hình và có chức năng liên kết đa ứng dụng.

### Rủi ro cần đánh giá

1. Dữ liệu metadata và ID có thể vẫn là dữ liệu cá nhân.
2. Vendor có thể tạo hoặc nhận hồ sơ hành vi vượt mục đích thống kê tổng hợp.
3. SDK có thể tự khởi chạy trước khi đáp ứng điều kiện xử lý theo mục đích.
4. Dữ liệu có thể được chuyển cho mạng quảng cáo, subprocessor hoặc dùng lại.
5. Việc rút đồng ý, xóa dữ liệu hoặc gỡ SDK chưa chắc xóa dữ liệu đã gửi trước đó.

### Kế hoạch review

- Kiểm tra data flow của SDK bằng công cụ network với dữ liệu thử.
- Đối chiếu mục đích analytics và marketing; chỉ kích hoạt luồng được phép.
- Loại nội dung nhạy cảm và PII khỏi sự kiện; kiểm tra auto-collection.
- Xác minh API/quy trình rút lựa chọn và xóa dữ liệu, subprocessor, cross-border transfer.
- Đưa rủi ro liên kết/xâm nhập quyền riêng tư vào PIA/DPIA khi phù hợp.
- Phê duyệt chỉ sau khi nghĩa vụ và kiểm soát theo mục đích được chứng minh.

**Thuật ngữ “không dùng cookie” không đồng nghĩa “không theo dõi” hay “không xử lý dữ liệu cá nhân”.**

## 25. Tình huống C: Sử dụng dịch vụ AI để tóm tắt ticket

Một nhóm sản phẩm muốn gửi nội dung hội thoại hỗ trợ tới dịch vụ AI bên ngoài để tạo bản tóm tắt. Ticket có thể chứa tên khách, email, số đơn, địa chỉ giao hàng, tranh chấp thanh toán và thông tin khác do khách tự nhập.

### Các câu hỏi phải làm rõ

| Chủ đề | Câu hỏi |
| --- | --- |
| Prompt/data input | Có thể loại hoặc thay thế PII trước khi gửi không? |
| Model training | Dữ liệu được dùng để huấn luyện/cải thiện model hay chỉ suy luận trong phạm vi dịch vụ? |
| Retention | Prompt, output, log và dữ liệu hỗ trợ được giữ bao lâu? |
| Subprocessor | Có nhà cung cấp mô hình/hạ tầng khác nhận dữ liệu không? |
| Output | Tóm tắt có thể chứa dữ liệu nhạy cảm hoặc gắn nhầm với ticket khác không? |
| Access | Nhân sự hỗ trợ vendor có thể đọc nội dung không, theo điều kiện nào? |
| Deletion | Có thể xóa input/output và dấu vết liên quan theo nghĩa vụ không? |
| Cross-border | Dữ liệu và quyền truy cập đi qua địa điểm nào? |
| Incident | Có quy trình báo tin và cung cấp dữ kiện nếu dữ liệu bị lộ không? |
| Exit | Khi ngừng dùng AI, có thể xác nhận dữ liệu không bị tiếp tục sử dụng ngoài phạm vi được phép không? |

### Phương án giảm rủi ro

- Chỉ gửi nội dung cần tóm tắt, không toàn bộ lịch sử tài khoản.
- Redact thông tin cá nhân không cần và kiểm tra cả output; không mặc định redaction luôn hoàn hảo.
- Có điều kiện hợp đồng/kỹ thuật cho mục đích xử lý và việc dùng dữ liệu để huấn luyện.
- Tách tenant và scope API key, hạn chế log và retention, kiểm thử cross-user/cross-ticket.
- Giới hạn triển khai thử bằng dữ liệu tổng hợp trước khi có phê duyệt sử dụng dữ liệu thật.
- Đánh giá tác động nếu xử lý dữ liệu nhạy cảm, quy mô lớn hoặc tạo kết quả có thể gây bất lợi.

Vendor có thể khẳng định “zero data retention”; cần hiểu **phạm vi ngoại lệ**, chẳng hạn hệ thống chống lạm dụng, log kỹ thuật, yêu cầu pháp lý hoặc dữ liệu đã qua bên phụ. Không suy diễn một khẩu hiệu thành cam kết xóa tuyệt đối.

## 26. Tình huống D: Vendor giao vận và dữ liệu theo từng đơn

Đối tác vận chuyển cần tên người nhận, số liên hệ, địa chỉ và thông tin giao hàng. Những dữ liệu này **thực sự có thể cần cho mục đích**. Rà soát không phải cấm chia sẻ, mà là bảo đảm chỉ có đúng các đơn được giao cho đối tác và đúng trường cần.

Các ca kiểm thử gồm:

- Đối tác A không đọc được đơn do đối tác B thực hiện.
- Khi đơn đã kết thúc hoặc phân công đổi, quyền truy cập bị thu hồi theo chính sách.
- API không trả lịch sử giao dịch, số thẻ hoặc ghi chú chăm sóc khách ngoài mục đích.
- Có kênh nhận cập nhật/xóa dữ liệu hợp lệ và thời hạn lưu sau giao hàng.
- Nhân sự/cộng tác viên của đối tác chỉ thấy đơn được giao, có audit.
- Export và thiết bị offline được bảo vệ; không giữ danh sách khách vô thời hạn.
- Khi xảy ra mất thiết bị hoặc tài khoản bị xâm nhập, đối tác có nghĩa vụ báo và phối hợp phù hợp.

Cần đánh giá cả luồng **server-to-server**, tài khoản courier trên mobile, bản sao CSV, log và vendor phụ. Một kiểm thử API thành công không chứng minh dữ liệu đã được xóa trên điện thoại nhân viên đối tác.

## 27. Bộ checklist rà soát nhà cung cấp trước, trong và sau hợp tác

### Trước khi ký hoặc tích hợp

- [ ] Có business owner và mục đích sử dụng cụ thể.
- [ ] Đã phân loại dữ liệu cá nhân, nguồn, chủ thể và mức nhạy cảm.
- [ ] Có sơ đồ luồng dữ liệu, gồm log, backup, support và subprocessor.
- [ ] Vai trò các bên theo hoạt động xử lý đã được xem xét.
- [ ] Đã sàng lọc mức rủi ro và nghĩa vụ PIA/DPIA khi phù hợp.
- [ ] Đã cân nhắc giải pháp ít dữ liệu hơn hoặc không cần vendor.
- [ ] Đã hỏi và đánh giá bằng chứng phù hợp với scope sản phẩm.
- [ ] Đã xác minh mục đích sử dụng thứ cấp, AI/model training và quảng cáo nếu liên quan.
- [ ] Có điều khoản xử lý dữ liệu và bảo mật phù hợp với vai trò/pháp luật.
- [ ] Đã xác minh địa điểm xử lý, subprocessor và điều kiện chuyển dữ liệu áp dụng.
- [ ] Có cách đáp ứng quyền của chủ thể dữ liệu, sự cố và xóa dữ liệu.
- [ ] Có quyết định phê duyệt rõ, owner, rủi ro còn lại và điều kiện.

### Khi cấu hình và vận hành

- [ ] Chỉ gửi các trường được duyệt; kiểm thử SDK/event/API và metadata.
- [ ] API key/service account có scope tối thiểu, MFA/JIT khi thích hợp.
- [ ] Tenant và quyền truy cập theo bản ghi/trường được kiểm thử.
- [ ] Consent/lựa chọn theo mục đích được thực thi khi áp dụng.
- [ ] Log, crash report và support không thu thập PII ngoài phạm vi.
- [ ] Retention, backup, export và cấu hình xóa được thiết lập/kiểm chứng.
- [ ] Có theo dõi thay đổi vendor, subprocessor, nơi lưu và SDK.
- [ ] Có kênh sự cố và khả năng hỗ trợ chủ thể dữ liệu.
- [ ] Ngoại lệ và hành động tồn đọng được theo dõi đến khi kiểm chứng.
- [ ] Quyền truy cập và chứng cứ được review theo mức rủi ro.

### Khi gia hạn, thay đổi hoặc kết thúc

- [ ] Có review lại phạm vi dữ liệu, mục đích, đối tác và quyền.
- [ ] Đã kiểm tra chứng cứ mới, phát hiện kiểm toán và sự cố.
- [ ] Đã cập nhật hợp đồng/đánh giá tác động nếu cần.
- [ ] Tắt luồng gửi dữ liệu và thu hồi tài khoản, API key, webhook.
- [ ] Nhận lại dữ liệu cần thiết qua kênh an toàn.
- [ ] Có xác nhận xóa dữ liệu, phạm vi backup/bản sao và ngoại lệ hợp lệ.
- [ ] Kiểm thử không còn quyền và không còn dữ liệu gửi tiếp.
- [ ] Cập nhật inventory và lưu hồ sơ quyết định theo chính sách.

## 28. Câu hỏi tự kiểm tra

1. Vì sao một nhà cung cấp có chứng chỉ an ninh còn hiệu lực vẫn có thể không phù hợp với hoạt động xử lý dữ liệu cá nhân cụ thể?
2. Phân biệt nhà cung cấp xử lý theo chỉ dẫn với bên nhận tự quyết định mục đích. Tại sao phân loại phải theo từng luồng?
3. Một ứng dụng chỉ gửi mã định danh đã băm cho SDK quảng cáo. Có thể kết luận không còn dữ liệu cá nhân không? Vì sao?
4. Data residency chỉ cho biết region lưu dữ liệu chính. Cần xem thêm những vị trí và hình thức truy cập nào?
5. Khi một vendor thêm subprocessor để hỗ trợ AI, những phần nào của review cần cập nhật?
6. Nếu nhà cung cấp đã xóa dữ liệu khỏi production nhưng backup còn giữ sáu tháng, điều đó ảnh hưởng gì đến cách đánh giá?
7. Tại sao kiểm thử payload thực tế quan trọng dù DPA đã quy định không chia sẻ trường nhạy cảm?
8. Một nhà cung cấp có API xóa nhưng không thể giải thích cách xóa khỏi log và index. Bạn ghi kết quả là pass, fail hay evidence gap? Cần bước gì tiếp?
9. Khi token tích hợp bị lộ và đã quay vòng, những loại bằng chứng và dữ liệu nào vẫn cần xem xét?
10. Nếu tổ chức ngừng dùng SaaS nhưng quên thu hồi webhook, rủi ro nào còn tiếp diễn?
11. Điều gì khác nhau giữa biện pháp giảm rủi ro *planned*, *implemented* và *verified* khi quyết định phê duyệt?
12. Tại sao không được dùng một ngoại lệ quản trị nội bộ để bỏ qua nghĩa vụ pháp lý bắt buộc?

## 29. Tổng kết

**Rà soát nhà cung cấp** là một quy trình bảo vệ quyền riêng tư và quản trị rủi ro xuyên suốt thời gian hợp tác, không phải thao tác thu thập chứng chỉ trước khi mua phần mềm. Một đánh giá hiệu quả xác định **mục đích, loại dữ liệu, vai trò, bên nhận, nơi xử lý, bên xử lý phụ, thời gian lưu, khả năng xóa, quyền của chủ thể, mức độ an ninh và cách kiểm chứng bằng chứng**.

Nên ưu tiên **Privacy by Design**: không gửi dữ liệu không cần, giới hạn danh tính và quyền truy cập, minh bạch với chủ thể, kiểm soát mục đích chia sẻ, lưu giữ và xóa đúng vòng đời, gắn PIA/DPIA với thay đổi có rủi ro, và chuẩn bị từ trước cách ứng phó sự cố hoặc chấm dứt hợp tác. Hợp đồng giúp phân định nghĩa vụ, còn **kiểm thử và audit thực tế mới cho biết các giới hạn đã cam kết có đang hoạt động hay không**.
