# Quy trình exception

Quy trình exception (quản lý ngoại lệ) là cơ chế có kiểm soát để xem xét và cho phép một yêu cầu nội bộ về an toàn thông tin không được áp dụng đầy đủ trong một phạm vi, điều kiện và khoảng thời gian xác định. Ngoại lệ có thể cần thiết khi hệ thống cũ chưa hỗ trợ kiểm soát mới, hoạt động kinh doanh có phụ thuộc đặc thù hoặc việc đáp ứng ngay một yêu cầu sẽ gây gián đoạn đáng kể. Tuy nhiên, ngoại lệ làm phát sinh hoặc duy trì rủi ro, vì vậy phải có căn cứ, đánh giá tác động, biện pháp bù trừ, người phê duyệt đúng thẩm quyền và kế hoạch đưa hệ thống trở lại trạng thái đáp ứng.

Trong chương trình SECURITY_GOVERNANCE_RISK, quản lý ngoại lệ liên kết trực tiếp với khẩu vị rủi ro, đánh giá tác động, quyết định xử lý và theo dõi rủi ro còn lại. Quy trình giúp tổ chức biết yêu cầu nào đang không được đáp ứng, vì sao, ai chịu trách nhiệm, rủi ro nào được chấp nhận tạm thời và khi nào cần khắc phục. Ngoại lệ không phải là cách bỏ qua chính sách vô thời hạn hoặc thay thế việc quản lý rủi ro.

## 1. Ngoại lệ là gì và khi nào cần sử dụng?

Ngoại lệ (exception) là sự cho phép có giới hạn để không áp dụng hoặc áp dụng khác đi một yêu cầu nội bộ đã được phê duyệt. Ngoại lệ phải xác định rõ yêu cầu bị ảnh hưởng, tài sản hoặc hoạt động liên quan, lý do, thời hạn, rủi ro, biện pháp bù trừ và cấp phê duyệt.

Ví dụ, tiêu chuẩn nội bộ yêu cầu hệ thống phải sử dụng xác thực đa yếu tố (MFA). Một ứng dụng cũ không hỗ trợ MFA và chưa thể thay thế ngay. Đơn vị vận hành có thể đề nghị ngoại lệ trong thời gian di chuyển ứng dụng, kèm biện pháp bù trừ như giới hạn truy cập qua máy chủ trung gian, chỉ cho phép truy cập từ mạng quản trị, giám sát phiên và rà soát tài khoản thường xuyên. Ngoại lệ cần có ngày hết hạn và kế hoạch nâng cấp hoặc thay thế ứng dụng.

Ngoại lệ chỉ nên được xem xét khi:

- Yêu cầu áp dụng đã được xác định rõ và có chủ sở hữu.
- Có lý do nghiệp vụ hoặc kỹ thuật cụ thể khiến đơn vị chưa thể đáp ứng.
- Các phương án đáp ứng đầy đủ đã được xem xét, kể cả thay đổi quy trình, cấu hình hoặc thay thế hệ thống.
- Rủi ro phát sinh có thể được đánh giá và quản lý trong giới hạn được phép.
- Có biện pháp bù trừ khả thi và người chịu trách nhiệm thực hiện.
- Có lộ trình khắc phục, thời hạn và điều kiện chấm dứt ngoại lệ.

Không nên dùng ngoại lệ để hợp thức hóa việc thiếu ngân sách, thiếu kế hoạch hoặc không muốn thực hiện kiểm soát mà không phân tích nguyên nhân. Nếu yêu cầu không còn phù hợp với hoạt động hoặc rủi ro hiện tại, cần đưa yêu cầu đó vào quy trình sửa đổi chính sách hoặc tiêu chuẩn, thay vì liên tục gia hạn ngoại lệ cho cùng một trường hợp.

### 1.1. Phân biệt exception với các khái niệm liên quan

| Khái niệm | Ý nghĩa | Điểm khác biệt chính |
|---|---|---|
| Exception (ngoại lệ) | Cho phép không đáp ứng một yêu cầu nội bộ trong phạm vi và thời hạn được phê duyệt | Tập trung vào việc cho phép sai khác so với yêu cầu đã ban hành |
| Deviation (sai lệch) | Tình trạng thực tế khác với yêu cầu hoặc chuẩn | Là trạng thái được phát hiện; có thể chưa được phê duyệt và cần xử lý |
| Waiver (miễn trừ) | Quyết định miễn áp dụng một yêu cầu trong điều kiện xác định | Có thể được dùng như một dạng ngoại lệ; cách dùng phải theo quy định nội bộ và không tạo quyền miễn trừ nghĩa vụ pháp lý |
| Risk acceptance (chấp nhận rủi ro) | Quyết định giữ lại một mức rủi ro còn lại | Là quyết định về rủi ro; có thể đi kèm ngoại lệ nhưng không đồng nghĩa với việc cho phép vi phạm mọi yêu cầu |
| Compensating control (kiểm soát bù trừ) | Biện pháp thay thế hoặc bổ sung để giảm rủi ro khi kiểm soát chính chưa thể áp dụng | Là một biện pháp xử lý, không phải quyết định phê duyệt ngoại lệ |
| Corrective action (hành động khắc phục) | Hành động xử lý nguyên nhân của sai lệch hoặc vấn đề để ngăn tái diễn | Tập trung vào việc khắc phục và đưa trạng thái về phù hợp |

Một ngoại lệ có thể dẫn đến việc chấp nhận rủi ro còn lại, nhưng hai quyết định cần được ghi nhận riêng khi quy trình yêu cầu. Việc phê duyệt ngoại lệ không tự động chứng minh rủi ro đã nằm trong khẩu vị; người phê duyệt phải xem xét mức rủi ro và thẩm quyền chấp nhận tương ứng.

### 1.2. Ngoại lệ áp dụng cho loại yêu cầu nào?

Ngoại lệ thường liên quan đến yêu cầu nội bộ trong chính sách, tiêu chuẩn kỹ thuật, baseline cấu hình hoặc quy trình được tổ chức ban hành. Với guideline mang tính khuyến nghị, việc lựa chọn cách thực hiện khác có thể không cần quy trình ngoại lệ nếu tài liệu cho phép linh hoạt. Cần đọc đúng tính chất của yêu cầu trước khi mở hồ sơ.

Ngoại lệ nội bộ không thể tự miễn trừ nghĩa vụ do pháp luật, cơ quan quản lý hoặc hợp đồng bắt buộc đặt ra. Nếu yêu cầu có nguồn gốc pháp lý hoặc hợp đồng, đơn vị phải chuyển cho pháp chế, tuân thủ và cấp có thẩm quyền đánh giá. Chỉ có thể áp dụng cơ chế miễn trừ khi chính quy định hoặc bên có thẩm quyền cho phép rõ ràng; một quyết định nội bộ không đủ để xóa bỏ nghĩa vụ bên ngoài.

## 2. Nguyên tắc quản lý ngoại lệ

Một quy trình tốt cần cân bằng nhu cầu hoạt động với mức rủi ro mà tổ chức chấp nhận. Các nguyên tắc sau nên được áp dụng xuyên suốt:

1. **Có căn cứ:** ngoại lệ phải gắn với một yêu cầu xác định, lý do cụ thể và bằng chứng hỗ trợ.
2. **Phạm vi hẹp:** chỉ áp dụng cho hệ thống, tài sản, đơn vị, người dùng hoặc hoạt động được mô tả; tránh phê duyệt theo nhóm quá rộng.
3. **Có thời hạn:** ngoại lệ có ngày bắt đầu, ngày hết hạn và điều kiện rà soát; không mặc định tự gia hạn.
4. **Dựa trên rủi ro:** đánh giá khả năng xảy ra, tác động, kiểm soát hiện có và rủi ro còn lại trước khi quyết định.
5. **Có biện pháp bù trừ:** giảm rủi ro trong thời gian yêu cầu chưa được đáp ứng.
6. **Đúng thẩm quyền:** người phê duyệt phải có quyền chấp nhận mức rủi ro tương ứng và không có xung đột lợi ích chưa được xử lý.
7. **Có chủ sở hữu:** xác định người chịu trách nhiệm về rủi ro, hành động bù trừ và kế hoạch khắc phục.
8. **Có thể kiểm chứng:** quyết định, kiểm soát và việc rà soát phải có bằng chứng lưu lại.
9. **Được giám sát:** theo dõi trạng thái, điều kiện, thời hạn và thay đổi có thể làm ngoại lệ mất hiệu lực.
10. **Đóng đúng cách:** khi hết nhu cầu, phải xác minh đã đáp ứng yêu cầu hoặc có quyết định quản trị khác được phê duyệt.

Ngoại lệ càng rộng, kéo dài hoặc liên quan tài sản trọng yếu thì mức xem xét, giám sát và thẩm quyền phê duyệt càng cần chặt chẽ.

## 3. Vai trò và trách nhiệm

Quản lý ngoại lệ thường có nhiều bên tham gia. Đơn vị đề nghị hiểu lý do vận hành; risk owner chịu trách nhiệm về rủi ro; control owner xác định kiểm soát bù trừ; chức năng GRC hoặc an toàn thông tin kiểm tra phương pháp và tính đầy đủ; cấp quản lý có thẩm quyền quyết định.

| Vai trò | Trách nhiệm trong quy trình ngoại lệ |
|---|---|
| Requester (người đề nghị) | Mô tả yêu cầu chưa đáp ứng, phạm vi, lý do, thời hạn mong muốn và cung cấp bằng chứng |
| Business / system owner (chủ sở hữu nghiệp vụ hoặc hệ thống) | Xác nhận nhu cầu, tác động đến hoạt động, phương án thay thế và nguồn lực khắc phục |
| Risk owner (chủ sở hữu rủi ro) | Chịu trách nhiệm về đánh giá, kế hoạch xử lý, rủi ro còn lại và việc theo dõi ngoại lệ |
| Control owner (chủ sở hữu kiểm soát) | Đánh giá ảnh hưởng đến kiểm soát, đề xuất và vận hành biện pháp bù trừ |
| Information Security / GRC | Hướng dẫn phương pháp, kiểm tra hồ sơ, thách thức đánh giá và theo dõi danh mục ngoại lệ |
| Legal / Compliance / Privacy | Xác định nghĩa vụ pháp lý, quy định ngành, hợp đồng và giới hạn không thể miễn trừ |
| Approver (người phê duyệt) | Quyết định theo thẩm quyền, xem xét rủi ro, điều kiện, thời hạn và nguồn lực |
| Auditor / assurance function | Đánh giá độc lập thiết kế và vận hành của quy trình theo phạm vi được giao; không thay người phê duyệt |

Người đề nghị không nên tự phê duyệt ngoại lệ của chính mình nếu điều đó làm mất tính độc lập hoặc trái ma trận phân quyền. Risk owner và control owner có thể là cùng một người trong một số trường hợp, nhưng cần ghi rõ trách nhiệm và xem xét cách kiểm tra độc lập phù hợp.

### 3.1. Ma trận RACI tham khảo

| Hoạt động | Requester | Risk owner | Control owner | GRC / An toàn thông tin | Approver | Pháp chế / Tuân thủ |
|---|---|---|---|---|---|---|
| Xác định yêu cầu và phạm vi | R | A | C | C | I | C |
| Nêu lý do và phương án thay thế | R | A | C | C | I | C |
| Đánh giá rủi ro | C | A/R | C | C | I | C |
| Đề xuất kiểm soát bù trừ | C | A | R | C | I | C |
| Kiểm tra nghĩa vụ bên ngoài | C | A | I | C | I | R |
| Phê duyệt ngoại lệ | I | R (trình) | C | C | A | C |
| Vận hành và giám sát kiểm soát bù trừ | I | A | R | C | I | I |
| Rà soát và đề xuất gia hạn hoặc đóng | C | A/R | R | C | I | C |
| Phê duyệt gia hạn, thu hồi hoặc quyết định đóng cần phê duyệt | I | R (trình) | C | C | A | C |

R là người thực hiện (Responsible), A là người chịu trách nhiệm cuối cùng (Accountable), C là người được tham vấn (Consulted), I là người được thông báo (Informed). Ma trận cần được điều chỉnh theo mô hình tổ chức; mỗi hoạt động phải có một vai trò chịu trách nhiệm cuối cùng rõ ràng.

## 4. Vòng đời xử lý một yêu cầu ngoại lệ

Quy trình nên được triển khai như một vòng đời có trạng thái và cổng phê duyệt rõ ràng. Các bước có thể được hỗ trợ bởi hệ thống quản lý yêu cầu hoặc sổ đăng ký rủi ro, nhưng công cụ không thay thế việc đánh giá và quyết định của người có thẩm quyền.

```mermaid
flowchart TD
    A[Phát hiện yêu cầu chưa đáp ứng] --> B[Lập đề nghị ngoại lệ]
    B --> C[Kiểm tra hồ sơ và nguồn yêu cầu]
    C --> D{Có nghĩa vụ pháp lý hoặc hợp đồng?}
    D -->|Có hoặc chưa rõ| E[Pháp chế / Tuân thủ xác định khả năng áp dụng]
    D -->|Không| F[Đánh giá rủi ro và phương án thay thế]
    E --> G{Có cơ sở cho phép?}
    G -->|Không| X[Từ chối và lập kế hoạch đáp ứng]
    G -->|Có| F
    F --> H[Thiết kế kiểm soát bù trừ và kế hoạch khắc phục]
    H --> I[Trình đúng cấp phê duyệt]
    I --> J{Quyết định}
    J -->|Từ chối| X
    J -->|Yêu cầu bổ sung| C
    J -->|Phê duyệt có điều kiện| K[Ghi sổ và triển khai]
    K --> L[Giám sát và rà soát định kỳ]
    L --> M{Đến hạn hoặc có sự kiện kích hoạt?}
    M -->|Chưa| L
    M -->|Có| N{Đáp ứng yêu cầu?}
    N -->|Có| O[Xác minh và đóng ngoại lệ]
    N -->|Chưa| P[Đánh giá lại, gia hạn hoặc chuyển cấp]
    P --> I
```

### 4.1. Bước 1 – Nhận diện yêu cầu chưa đáp ứng

Yêu cầu ngoại lệ có thể phát sinh từ đánh giá rủi ro, kiểm toán, kiểm tra cấu hình, dự án mới, thay đổi hệ thống, đánh giá nhà cung cấp hoặc hoạt động vận hành. Đơn vị phát hiện cần ghi lại yêu cầu cụ thể, nguồn ban hành, phiên bản tài liệu và bằng chứng cho thấy hiện trạng chưa đáp ứng.

Không nên chỉ ghi “không thể tuân thủ chính sách”. Cần xác định điều khoản hoặc kiểm soát nào bị ảnh hưởng, áp dụng cho tài sản nào, ai là chủ sở hữu và tình trạng sai lệch bắt đầu từ khi nào.

### 4.2. Bước 2 – Lập đề nghị ngoại lệ

Requester lập hồ sơ và xác định phạm vi tối thiểu cần thiết. Hồ sơ cần mô tả lý do, tác động nếu không được chấp thuận, thời hạn đề nghị, phương án thay thế đã xem xét, người chịu trách nhiệm và kế hoạch đưa trạng thái trở lại phù hợp.

Yêu cầu không nên được viết theo cách chung chung như “miễn MFA cho hệ thống kế toán”. Cần ghi rõ hệ thống, môi trường, tài khoản hoặc nhóm người dùng, đường truy cập, dữ liệu liên quan và những trường hợp không thuộc ngoại lệ.

### 4.3. Bước 3 – Kiểm tra tính hợp lệ và nguồn yêu cầu

GRC hoặc đầu mối được giao xác minh:

- Yêu cầu có còn hiệu lực và áp dụng cho đối tượng được đề nghị không?
- Yêu cầu là bắt buộc theo chính sách, tiêu chuẩn hay chỉ là khuyến nghị?
- Có liên quan đến luật, quy định, hợp đồng hoặc cam kết với khách hàng không?
- Đơn vị có thể đáp ứng bằng phương án khác mà không cần ngoại lệ không?
- Người đề nghị, chủ sở hữu rủi ro và người phê duyệt dự kiến đã được xác định chưa?

Nếu yêu cầu liên quan nghĩa vụ bên ngoài hoặc chưa rõ khả năng miễn trừ, phải tham vấn pháp chế và tuân thủ trước khi tiếp tục. Không phê duyệt ngoại lệ nội bộ để bỏ qua nghĩa vụ bắt buộc.

### 4.4. Bước 4 – Đánh giá rủi ro

Risk owner phối hợp với các bên liên quan đánh giá rủi ro do yêu cầu chưa được đáp ứng. Phân tích cần xem xét:

- Tài sản, dữ liệu, dịch vụ và mục tiêu kinh doanh bị ảnh hưởng.
- Mối đe dọa, điểm yếu và kịch bản có thể xảy ra.
- Khả năng xảy ra và tác động trong phạm vi ngoại lệ.
- Kiểm soát hiện có, điểm yếu của kiểm soát và bằng chứng về hiệu lực.
- Rủi ro vốn có và rủi ro còn lại sau khi áp dụng biện pháp bù trừ.
- Phụ thuộc vào hệ thống, đơn vị, nhà cung cấp hoặc môi trường khác.
- Hậu quả nếu ngoại lệ bị lạm dụng, kéo dài hoặc không được đóng đúng hạn.

Kết quả cần được so sánh với khẩu vị rủi ro và ngưỡng chuyển cấp. Nếu rủi ro vượt giới hạn hoặc có thể gây tác động nghiêm trọng, hồ sơ phải được trình cấp có thẩm quyền cao hơn hoặc bị từ chối.

### 4.5. Bước 5 – Xem xét phương án thay thế và kiểm soát bù trừ

Trước khi chấp nhận ngoại lệ, cần xem xét có thể đáp ứng yêu cầu bằng cách thay đổi kiến trúc, nâng cấp, thay thế hệ thống, giới hạn chức năng, điều chỉnh quy trình hoặc áp dụng kiểm soát khác hay không.

Nếu vẫn cần ngoại lệ, kiểm soát bù trừ phải có khả năng giảm rủi ro thực tế. Ví dụ, khi hệ thống chưa hỗ trợ MFA, có thể giới hạn truy cập qua máy chủ trung gian được bảo vệ, chỉ cho phép từ thiết bị quản trị được quản lý, giới hạn tài khoản, ghi lại phiên và cảnh báo hành vi bất thường. Cần kiểm tra tính độc lập và hiệu lực của biện pháp bù trừ; không nên chỉ liệt kê các biện pháp mà không chỉ ra ai vận hành và bằng chứng nào xác nhận.

### 4.6. Bước 6 – Phê duyệt theo thẩm quyền

Hồ sơ được trình cấp có thẩm quyền theo mức rủi ro, loại yêu cầu, phạm vi và thời hạn. Người phê duyệt xem xét căn cứ, tác động, phương án thay thế, kiểm soát bù trừ, rủi ro còn lại và khả năng khắc phục.

Quyết định có thể là:

- **Phê duyệt:** cho phép ngoại lệ trong phạm vi và thời hạn đã xác định.
- **Phê duyệt có điều kiện:** chỉ có hiệu lực khi một số kiểm soát hoặc điều kiện được thực hiện trước hoặc trong thời hạn.
- **Yêu cầu bổ sung:** hồ sơ chưa đủ thông tin hoặc cần đánh giá thêm.
- **Từ chối:** rủi ro không thể chấp nhận, không có căn cứ hợp lệ hoặc có phương án đáp ứng khả thi hơn.
- **Chuyển cấp:** vấn đề vượt quyền hạn hoặc cần quyết định của cấp cao hơn.

Phê duyệt phải ghi người quyết định, ngày, căn cứ, điều kiện, thời hạn, risk owner và ngày rà soát. Nếu phê duyệt điện tử, cần lưu dấu vết định danh, thời điểm và nội dung được chấp thuận.

### 4.7. Bước 7 – Ghi nhận và triển khai

Sau phê duyệt, GRC cập nhật sổ đăng ký ngoại lệ và liên kết hồ sơ với tài sản, rủi ro, kiểm soát, phát hiện hoặc dự án liên quan. Control owner triển khai biện pháp bù trừ; risk owner theo dõi; đơn vị vận hành lưu bằng chứng. Ngoại lệ chưa được phê duyệt không được coi là hợp lệ chỉ vì đã gửi yêu cầu hoặc đã có trong danh sách chờ.

Nếu điều kiện tiên quyết chưa hoàn thành, trạng thái phải thể hiện rõ ngoại lệ chưa có hiệu lực hoặc chưa được phép vận hành theo cách sai lệch. Các bên cần xác định biện pháp tạm thời để không tạo khoảng trống kiểm soát.

### 4.8. Bước 8 – Giám sát trong thời hạn ngoại lệ

Việc giám sát cần kiểm tra kiểm soát bù trừ có được thực hiện đúng kỳ, phạm vi có thay đổi không và rủi ro còn lại có tăng lên không. Các sự kiện như sự cố, thay đổi kiến trúc, thay nhà cung cấp, phát sinh dữ liệu nhạy cảm hoặc suy giảm kiểm soát có thể kích hoạt đánh giá lại ngay.

Risk owner cần báo cáo khi điều kiện phê duyệt không còn được đáp ứng, kiểm soát bù trừ thất bại hoặc thời hạn khắc phục không khả thi. GRC theo dõi thời hạn và cảnh báo trước ngày hết hạn để có đủ thời gian quyết định.

### 4.9. Bước 9 – Rà soát, gia hạn hoặc đóng

Trước ngày hết hạn, đơn vị phải chứng minh đã đáp ứng yêu cầu hoặc lập đề nghị gia hạn mới. Gia hạn không được tự động; cần đánh giá lại rủi ro, lý do chậm khắc phục, hiệu lực kiểm soát bù trừ, thời hạn mới và thẩm quyền phê duyệt. Việc gia hạn lặp lại cần được xem là dấu hiệu cho thấy kế hoạch khắc phục hoặc yêu cầu gốc cần được xem xét ở cấp governance.

Khi yêu cầu đã được đáp ứng, người có trách nhiệm xác minh bằng chứng, cập nhật trạng thái và đóng ngoại lệ. Nếu rủi ro vẫn tồn tại nhưng tổ chức quyết định duy trì lâu dài, cần xem xét sửa đổi yêu cầu hoặc tạo một quyết định chấp nhận rủi ro theo đúng quy trình, thay vì giữ ngoại lệ tạm thời vô thời hạn.

## 5. Nội dung tối thiểu của hồ sơ ngoại lệ

Sổ đăng ký ngoại lệ (exception register) giúp tổ chức theo dõi các trường hợp đang mở, đã phê duyệt, sắp hết hạn, quá hạn hoặc đã đóng. Mỗi hồ sơ nên có định danh duy nhất và tối thiểu các thông tin sau:

| Trường thông tin | Nội dung cần ghi |
|---|---|
| Exception ID | Mã định danh duy nhất |
| Requester và đơn vị | Người đề nghị, đơn vị và thông tin liên hệ |
| Yêu cầu gốc | Chính sách, tiêu chuẩn, điều khoản, phiên bản và mục yêu cầu bị ảnh hưởng |
| Phạm vi | Hệ thống, tài sản, dữ liệu, môi trường, tài khoản, địa điểm và người dùng liên quan |
| Lý do | Nguyên nhân nghiệp vụ hoặc kỹ thuật, bằng chứng và các phương án đã xem xét |
| Risk owner | Người chịu trách nhiệm về rủi ro phát sinh |
| Risk assessment | Kịch bản, khả năng xảy ra, tác động, mức rủi ro và giả định |
| Existing controls | Kiểm soát hiện có và bằng chứng hiệu lực |
| Compensating controls | Biện pháp bù trừ, control owner, tần suất và bằng chứng cần lưu |
| Treatment plan | Hành động khắc phục, nguồn lực, phụ thuộc và mốc hoàn thành |
| Residual risk | Mức rủi ro còn lại sau biện pháp bù trừ |
| Approval | Người phê duyệt, thẩm quyền, ngày quyết định và điều kiện |
| Validity period | Ngày bắt đầu, ngày hết hạn và lịch rà soát |
| Status | Nháp, chờ đánh giá, chờ phê duyệt, được phê duyệt, bị từ chối, quá hạn, đang đóng, đã đóng hoặc bị thu hồi |
| Evidence and history | Hồ sơ hỗ trợ, lịch sử thay đổi, rà soát, gia hạn và đóng |

Hồ sơ phải liên kết được với sổ đăng ký rủi ro. Một ngoại lệ có thể liên quan nhiều rủi ro, nhưng cần xác định rõ mối quan hệ và risk owner của từng rủi ro. Không nên gộp nhiều hệ thống hoặc yêu cầu khác nhau vào một hồ sơ nếu chúng có mức rủi ro, chủ sở hữu hoặc thời hạn khác nhau.

## 6. Đánh giá rủi ro và xác định thời hạn

Thời hạn ngoại lệ phải đủ để xử lý nguyên nhân nhưng ngắn nhất có thể trong điều kiện thực tế. Không nên đặt thời hạn quá dài chỉ để giảm công việc gia hạn, vì điều đó làm giảm tần suất xem xét rủi ro.

Khi xác định thời hạn, cần xem xét:

- Mức độ nhạy cảm và trọng yếu của tài sản hoặc dữ liệu.
- Khả năng khai thác điểm yếu và mức tác động nếu xảy ra sự cố.
- Mức độ hiệu quả và độ tin cậy của kiểm soát bù trừ.
- Tốc độ thay đổi của môi trường và mức độ phụ thuộc bên ngoài.
- Thời gian thực tế để nâng cấp, thay thế hoặc thiết kế lại hệ thống.
- Nghĩa vụ, cam kết hoặc mốc thời gian bắt buộc có liên quan.
- Năng lực giám sát và khả năng phát hiện khi rủi ro tăng.

Tổ chức có thể quy định các mức thời hạn tối đa theo phân loại rủi ro, nhưng các mức này phải được cấp có thẩm quyền phê duyệt và không được dùng để thay thế đánh giá từng trường hợp. Rủi ro cao có thể cần thời hạn ngắn hơn, giám sát thường xuyên hơn hoặc không cho phép ngoại lệ.

### 6.1. Kiểm soát bù trừ cần có tiêu chí kiểm chứng

Một biện pháp bù trừ tốt phải mô tả:

1. Rủi ro hoặc nguyên nhân nào được biện pháp xử lý.
2. Biện pháp được triển khai ở đâu và bao phủ đối tượng nào.
3. Ai thực hiện và ai chịu trách nhiệm duy trì.
4. Tần suất thực hiện và điều kiện kích hoạt.
5. Bằng chứng nào chứng minh biện pháp đã vận hành.
6. Cách phát hiện khi biện pháp thất bại hoặc không còn hiệu lực.
7. Phương án xử lý khi phát hiện sai lệch.

Ví dụ, “tăng giám sát truy cập” chưa đủ cụ thể. Cần xác định nguồn nhật ký, sự kiện cần cảnh báo, người trực theo dõi, thời gian phản hồi, cách xử lý cảnh báo và báo cáo chứng minh hoạt động giám sát.

## 7. Ngoại lệ khẩn cấp

Trong một số tình huống, tổ chức cần xử lý khẩn cấp để duy trì dịch vụ hoặc khắc phục sự cố. Quy trình khẩn cấp có thể rút ngắn bước chuẩn bị, nhưng vẫn phải giữ các kiểm soát tối thiểu và có phê duyệt phù hợp.

Ngoại lệ khẩn cấp cần:

- Có sự kiện và lý do cấp thiết được ghi nhận.
- Giới hạn phạm vi và thời gian tối thiểu cần thiết.
- Có người chịu trách nhiệm và người phê duyệt khẩn cấp được ủy quyền.
- Có biện pháp bù trừ và giám sát ngay khi áp dụng.
- Ghi lại thời điểm bắt đầu, thay đổi và người thực hiện.
- Được rà soát hồi tố trong thời hạn do tổ chức quy định.
- Được chuyển sang quy trình thông thường, đóng hoặc thu hồi sau khi tình huống khẩn cấp kết thúc.

Nếu không thể có phê duyệt trước vì tình huống đe dọa an toàn con người hoặc tính liên tục của dịch vụ, quy trình phải quy định rõ ai được phép hành động tạm thời và ai phải phê chuẩn sau đó. Rà soát hồi tố không được dùng để hợp thức hóa một hành động trái thẩm quyền có chủ ý.

## 8. Gia hạn, thu hồi và đóng ngoại lệ

### 8.1. Gia hạn

Đề nghị gia hạn cần được gửi trước ngày hết hạn đủ lâu để thẩm định. Hồ sơ gia hạn phải giải thích:

- Vì sao kế hoạch khắc phục chưa hoàn thành.
- Công việc đã thực hiện và bằng chứng tiến độ.
- Rủi ro hiện tại và hiệu lực kiểm soát bù trừ.
- Tác động nếu tiếp tục hoặc chấm dứt ngoại lệ.
- Thời hạn mới, mốc trung gian và nguồn lực cần thiết.
- Người phê duyệt theo đúng thẩm quyền.

Việc gia hạn nhiều lần cần được chuyển cấp để xem xét nguyên nhân gốc, tính khả thi của kế hoạch, trách nhiệm quản lý và khả năng thay đổi yêu cầu gốc.

### 8.2. Thu hồi hoặc chấm dứt sớm

Ngoại lệ có thể bị thu hồi trước hạn khi kiểm soát bù trừ thất bại, phạm vi thay đổi, phát sinh sự cố, rủi ro vượt ngưỡng, thông tin ban đầu không chính xác hoặc người phê duyệt xác định điều kiện không còn phù hợp. Khi thu hồi, tổ chức cần xác định hành động tức thời để đưa hệ thống về trạng thái đáp ứng hoặc hạn chế hoạt động cho đến khi có phương án hợp lệ.

### 8.3. Đóng ngoại lệ

Ngoại lệ chỉ được đóng khi:

- Yêu cầu gốc đã được đáp ứng và có bằng chứng xác minh; hoặc
- Có quyết định quản trị mới được phê duyệt thay thế, chẳng hạn yêu cầu đã được sửa đổi đúng thẩm quyền và đánh giá tác động đầy đủ.

Người đóng cần xác nhận kiểm soát bù trừ có thể được gỡ bỏ an toàn, các cấu hình tạm thời đã được xử lý, tài liệu và sổ đăng ký đã cập nhật, và các bên liên quan đã được thông báo. Hồ sơ đóng phải giữ lịch sử để phục vụ truy vết và kiểm toán.

## 9. Theo dõi, báo cáo và chỉ số

GRC hoặc đầu mối được giao cần duy trì báo cáo ngoại lệ để risk owner và lãnh đạo nhìn thấy các trường hợp có mức rủi ro cao, sắp hết hạn hoặc kéo dài. Một số chỉ số tham khảo:

| Chỉ số | Ý nghĩa quản trị |
|---|---|
| Số ngoại lệ đang hiệu lực theo mức rủi ro | Cho biết mức phơi nhiễm do các yêu cầu chưa được đáp ứng |
| Số ngoại lệ sắp hết hạn | Giúp ưu tiên rà soát, khắc phục hoặc trình gia hạn |
| Số ngoại lệ quá hạn | Cho thấy cơ chế thời hạn và chuyển cấp có đang hoạt động không |
| Tỷ lệ ngoại lệ được đóng đúng hạn | Đo khả năng đưa trạng thái trở lại phù hợp |
| Tỷ lệ gia hạn lặp lại | Cảnh báo kế hoạch khắc phục kéo dài hoặc yêu cầu gốc không phù hợp |
| Tỷ lệ kiểm soát bù trừ có bằng chứng đầy đủ | Phản ánh chất lượng giám sát trong thời gian ngoại lệ |
| Số ngoại lệ liên quan tài sản trọng yếu | Hỗ trợ lãnh đạo ưu tiên nguồn lực và quyết định |
| Thời gian trung bình từ đề nghị đến quyết định | Theo dõi hiệu quả xử lý, cần xem cùng chất lượng thẩm định |
| Số ngoại lệ bị thu hồi do kiểm soát thất bại | Cho thấy rủi ro và chất lượng vận hành kiểm soát bù trừ |

Mỗi chỉ số cần có định nghĩa, phạm vi, nguồn dữ liệu, người chịu trách nhiệm, tần suất và ngưỡng cảnh báo. Không nên chỉ đặt mục tiêu giảm số lượng ngoại lệ vì điều đó có thể khiến đơn vị không khai báo sai lệch. Cần khuyến khích khai báo trung thực và đánh giá chất lượng quyết định, thời gian tồn tại, rủi ro còn lại cùng hiệu lực kiểm soát.

### 9.1. Nhịp rà soát

Tần suất rà soát nên dựa trên mức rủi ro và điều kiện phê duyệt. Ngoại lệ rủi ro cao hoặc có kiểm soát bù trừ phức tạp có thể cần kiểm tra hằng tuần hoặc hằng tháng; trường hợp rủi ro thấp hơn có thể rà soát theo chu kỳ dài hơn nếu phù hợp. Ngoài lịch định kỳ, sự cố, thay đổi hệ thống, thay đổi nhà cung cấp hoặc dấu hiệu kiểm soát suy giảm phải kích hoạt rà soát ngay.

## 10. Ví dụ thực tế: ngoại lệ MFA cho hệ thống cũ

Một tổ chức vận hành hệ thống quản lý kho đã được triển khai từ lâu. Hệ thống xử lý dữ liệu đơn hàng và kết nối với một số dịch vụ nội bộ. Tiêu chuẩn an toàn thông tin yêu cầu MFA cho mọi tài khoản truy cập từ xa, nhưng ứng dụng cũ không hỗ trợ cơ chế này. Nhà cung cấp dự kiến cần sáu tháng để nâng cấp.

### 10.1. Đề nghị và đánh giá

Chủ sở hữu hệ thống đề nghị ngoại lệ trong thời gian nâng cấp. Hồ sơ xác định rõ môi trường sản xuất, nhóm tài khoản hỗ trợ từ xa, đường truy cập và dữ liệu có thể truy cập. Risk owner đánh giá kịch bản tài khoản bị chiếm quyền, khả năng xảy ra, tác động đến hoạt động kho và dữ liệu đơn hàng. Chức năng GRC xác nhận yêu cầu MFA thuộc tiêu chuẩn nội bộ và pháp chế xác nhận không có nghĩa vụ bên ngoài nào được miễn trừ bởi đề nghị này.

### 10.2. Phương án bù trừ

Các bên đề xuất:

- Chỉ cho phép truy cập qua máy chủ trung gian được quản lý và có MFA.
- Chỉ sử dụng thiết bị quản trị đã đăng ký, cập nhật và bảo vệ theo tiêu chuẩn.
- Cấp tài khoản riêng, giới hạn quyền và giới hạn khung thời gian truy cập.
- Phê duyệt từng phiên truy cập từ xa đối với tài khoản đặc quyền.
- Ghi nhật ký phiên, cảnh báo truy cập bất thường và rà soát nhật ký theo lịch.
- Thu hồi ngay quyền của nhà cung cấp khi kết thúc công việc.
- Thực hiện mốc nâng cấp theo từng giai đoạn và kiểm tra tiến độ hằng tháng.

### 10.3. Quyết định và giám sát

Người có thẩm quyền xem xét rủi ro còn lại, tính hiệu lực của kiểm soát bù trừ và thời hạn sáu tháng. Quyết định ghi rõ phạm vi tài khoản, điều kiện, risk owner, control owner, ngày bắt đầu, ngày hết hạn và lịch rà soát. Nếu kiểm soát bù trừ không hoạt động hoặc phát sinh sự cố, ngoại lệ phải được xem xét lại hoặc thu hồi.

Khi nâng cấp hoàn tất, tổ chức kiểm thử MFA, xác minh tất cả tài khoản và đường truy cập thuộc phạm vi, lưu bằng chứng rồi đóng ngoại lệ. Nếu dự án chậm, đơn vị phải trình gia hạn trước khi hết hạn với đánh giá rủi ro mới; ngoại lệ không tự kéo dài.

## 11. Những sai lầm thường gặp

- **Phê duyệt ngoại lệ chỉ dựa trên lý do tiện lợi:** không đánh giá rủi ro hoặc phương án thay thế.
- **Phạm vi quá rộng:** cho phép cả hệ thống hoặc đơn vị không liên quan được miễn yêu cầu.
- **Không có ngày hết hạn:** ngoại lệ tạm thời trở thành trạng thái lâu dài.
- **Không xác định risk owner:** không ai chịu trách nhiệm theo dõi rủi ro còn lại.
- **Kiểm soát bù trừ chỉ được nêu trên giấy:** không có người vận hành, tần suất hoặc bằng chứng.
- **Nhầm phê duyệt ngoại lệ với chấp nhận rủi ro:** không kiểm tra đúng thẩm quyền và ngưỡng khẩu vị.
- **Dùng ngoại lệ nội bộ để bỏ qua luật hoặc hợp đồng:** tạo ra vi phạm nghĩa vụ bên ngoài.
- **Tự động gia hạn:** không đánh giá lại bối cảnh, hiệu lực kiểm soát và kế hoạch khắc phục.
- **Không theo dõi sự kiện kích hoạt:** rủi ro tăng nhưng ngoại lệ vẫn được giữ nguyên.
- **Đóng hồ sơ khi chỉ hoàn thành công việc:** chưa xác minh yêu cầu gốc đã được đáp ứng.
- **Không lưu quyết định và bằng chứng:** không thể giải trình khi kiểm toán hoặc xảy ra sự cố.

## 12. Tự kiểm tra quy trình exception

Khi xem xét một hồ sơ ngoại lệ, hãy tự hỏi:

- Yêu cầu gốc, nguồn ban hành và phạm vi áp dụng đã được xác định chính xác chưa?
- Đây là yêu cầu nội bộ hay nghĩa vụ pháp lý, quy định hoặc hợp đồng?
- Lý do ngoại lệ có bằng chứng và phương án đáp ứng khác đã được xem xét chưa?
- Tài sản, dữ liệu, dịch vụ và kịch bản rủi ro có được mô tả rõ không?
- Rủi ro còn lại có được so sánh với khẩu vị và ngưỡng chuyển cấp không?
- Kiểm soát bù trừ có người vận hành, tần suất, tiêu chí và bằng chứng không?
- Risk owner và người phê duyệt có đúng thẩm quyền, không có xung đột chưa xử lý không?
- Phạm vi và thời hạn ngoại lệ có được giới hạn ở mức cần thiết không?
- Có kế hoạch khắc phục, nguồn lực, mốc trung gian và ngày hết hạn không?
- Có cơ chế cảnh báo, rà soát, gia hạn, thu hồi và đóng không?
- Hồ sơ và quyết định có thể truy xuất khi cần kiểm toán không?

Quy trình exception giúp tổ chức xử lý những tình huống chưa thể đáp ứng yêu cầu một cách minh bạch và có trách nhiệm. Khi mỗi ngoại lệ được đánh giá theo rủi ro, giới hạn rõ phạm vi và thời hạn, có kiểm soát bù trừ cùng người chịu trách nhiệm, tổ chức có thể duy trì hoạt động trong điều kiện đặc thù mà vẫn theo dõi được rủi ro còn lại và đưa hệ thống trở lại trạng thái đáp ứng.
