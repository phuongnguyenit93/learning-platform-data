# Đóng ngoại lệ

Trong chương **Ngoại lệ rủi ro**, đóng ngoại lệ là quá trình xác nhận một ngoại lệ đã kết thúc hợp lệ, quyền sai khác được chấm dứt và các rủi ro phát sinh đã được xử lý hoặc chuyển sang cơ chế quản trị được phê duyệt. Việc đóng cần có căn cứ, người chịu trách nhiệm, xác minh kết quả và bằng chứng để chứng minh tổ chức không còn dựa vào quyền ngoại lệ đó trong hoạt động hiện tại.

Trong module **SECURITY_GOVERNANCE_RISK**, ngoại lệ thường cho phép một tài sản, hệ thống, quy trình hoặc đơn vị tạm thời sai khác khỏi chính sách, tiêu chuẩn hay yêu cầu kiểm soát. Ngoại lệ có thể được chấp thuận để duy trì hoạt động trong khi khắc phục một hạn chế, nhưng nó không xóa bỏ rủi ro. Đóng ngoại lệ đúng cách giúp tổ chức khôi phục trạng thái tuân thủ, cập nhật hồ sơ rủi ro, thu hồi quyền tạm thời, duy trì kiểm soát cần thiết và tạo bằng chứng phục vụ quyết định quản trị cũng như kiểm toán.

## 1. Đóng ngoại lệ là gì?

**Đóng ngoại lệ (exception closure)** là hoạt động kết thúc một quyết định cho phép sai khác có kiểm soát so với yêu cầu đã ban hành. Hồ sơ ngoại lệ được đóng khi tổ chức đã xác minh căn cứ kết thúc, xác định tình trạng tuân thủ sau ngoại lệ, xử lý rủi ro còn lại và ghi nhận quyết định đóng theo đúng thẩm quyền.

Một ngoại lệ thường được mở khi tổ chức chưa thể đáp ứng một yêu cầu, chẳng hạn:
- Một hệ thống cũ chưa hỗ trợ xác thực đa yếu tố (MFA).
- Một máy chủ chưa thể cài bản vá trong thời hạn tiêu chuẩn vì phụ thuộc ứng dụng.
- Một nhà cung cấp chưa hoàn tất một kiểm soát theo hợp đồng.
- Một nhóm cần quyền truy cập rộng trong khoảng thời gian phục vụ hoạt động đặc biệt.
- Một biện pháp kiểm soát tạm thời chưa thể triển khai do hạn chế kỹ thuật hoặc nguồn lực.

Ngoại lệ có thể được chấp thuận kèm biện pháp bù đắp, chủ sở hữu, phạm vi và ngày hết hạn. Đóng ngoại lệ là bước xác nhận tổ chức đã chấm dứt quyền sai khác đó hoặc đã thay thế nó bằng một quyết định quản trị mới hợp lệ.

Đóng ngoại lệ không đồng nghĩa với việc mọi rủi ro liên quan đã biến mất. Ví dụ, khi một hệ thống đã được nâng cấp để đáp ứng MFA, rủi ro chiếm quyền tài khoản có thể giảm nhưng vẫn cần được theo dõi qua các kiểm soát khác. Hồ sơ ngoại lệ có thể đóng, trong khi hồ sơ rủi ro liên quan vẫn tiếp tục mở.

## 2. Phân biệt đóng, hết hạn, thu hồi và gia hạn ngoại lệ

Các trạng thái này liên quan nhưng không thể dùng thay thế cho nhau.

| Khái niệm | Ý nghĩa | Hành động quản trị |
|---|---|---|
| Đóng ngoại lệ (Closed) | Quy trình ngoại lệ đã kết thúc và có bằng chứng xác nhận điều kiện đóng | Ghi kết quả, người phê duyệt, ngày đóng và cập nhật các hồ sơ liên quan |
| Hết hạn (Expired) | Ngày hết hiệu lực đã đến; quyền sai khác không còn được phép theo quyết định cũ | Ngừng áp dụng quyền ngoại lệ, đánh giá tình trạng tuân thủ và nâng cấp nếu chưa khắc phục |
| Thu hồi (Revoked) | Quyền ngoại lệ bị rút trước ngày hết hạn do điều kiện thay đổi hoặc không còn được chấp nhận | Thông báo, dừng hành vi được miễn trừ và xử lý hậu quả |
| Gia hạn (Renewed / Extended) | Cấp có thẩm quyền phê duyệt một khoảng thời gian mới sau khi đánh giá lại | Tạo quyết định hoặc phiên bản gia hạn có phạm vi, căn cứ và ngày hết hạn mới |
| Rút yêu cầu (Withdrawn) | Người yêu cầu rút hồ sơ trước khi ngoại lệ có hiệu lực hoặc trước khi quyết định được triển khai | Ghi lý do và xác nhận không còn hành động dựa trên yêu cầu |
| Thay thế (Superseded) | Ngoại lệ cũ được thay bằng một quyết định hoặc cơ chế kiểm soát mới | Liên kết hồ sơ cũ với quyết định thay thế và xác nhận phạm vi không bị bỏ trống |

Ngày hết hạn không tự động chứng minh ngoại lệ đã được khắc phục. Nếu yêu cầu gốc vẫn chưa được đáp ứng, tổ chức cần xác định hệ thống có đang vi phạm yêu cầu hay không, có cần dừng hoạt động, áp dụng biện pháp khẩn cấp hoặc xin quyết định mới hay không. Không được tiếp tục dựa vào ngoại lệ đã hết hạn như thể nó vẫn còn hiệu lực.

Gia hạn cũng không phải là đóng. Gia hạn giữ cho quyền sai khác tiếp tục có hiệu lực trong một khoảng thời gian mới sau khi đánh giá và phê duyệt lại. Nếu mục tiêu là kết thúc ngoại lệ, cần xác minh yêu cầu đã được đáp ứng hoặc có quyết định thay thế hợp lệ.

## 3. Vì sao cần quy trình đóng ngoại lệ?

Ngoại lệ thường được tạo ra để xử lý một tình huống tạm thời. Nếu không có cơ chế đóng, ngoại lệ có thể tồn tại lâu hơn dự kiến, biện pháp bù đắp không còn được duy trì và yêu cầu gốc bị quên lãng.

Quản lý đóng ngoại lệ giúp tổ chức:

1. Bảo đảm quyền sai khác chỉ tồn tại trong phạm vi và thời hạn đã được phê duyệt.
2. Xác nhận yêu cầu chính sách hoặc tiêu chuẩn đã được đáp ứng trở lại.
3. Thu hồi quyền truy cập, cấu hình hoặc cơ chế tạm thời không còn cần thiết.
4. Phát hiện ngoại lệ hết hạn nhưng chưa khắc phục.
5. Đánh giá lại rủi ro còn lại và xác định chủ sở hữu tiếp tục theo dõi.
6. Ngăn ngoại lệ cũ bị sử dụng làm tiền lệ cho các trường hợp mới.
7. Cung cấp bằng chứng về việc khắc phục, quyết định và trách nhiệm.

Một quy trình đóng rõ ràng cũng giúp phân biệt ba kết quả quan trọng: ngoại lệ được đóng vì đã khắc phục; ngoại lệ bị kết thúc vì đã thu hồi hoặc không còn áp dụng; và ngoại lệ hết hạn nhưng yêu cầu vẫn chưa đáp ứng. Ba trường hợp này có ý nghĩa tuân thủ khác nhau và cần được ghi nhận riêng.

## 4. Các điều kiện để đóng ngoại lệ

Trước khi đóng, cần xác định ngoại lệ thuộc loại nào và điều kiện kết thúc đã được đáp ứng hay chưa. Một hồ sơ chỉ nên đóng khi có đủ căn cứ theo quy trình của tổ chức.

### 4.1. Yêu cầu gốc đã được đáp ứng

Tổ chức cần xác minh kiểm soát hoặc yêu cầu từng được miễn trừ đã được triển khai đúng phạm vi. Ví dụ, nếu ngoại lệ cho phép hệ thống chưa bật MFA, cần xác nhận MFA đã được cấu hình cho đúng tài khoản, phương thức xác thực đã được kiểm tra và các tài khoản nằm ngoài phạm vi không bị bỏ sót.

### 4.2. Kiểm soát đã được kiểm tra

Có bằng chứng cho thấy kiểm soát không chỉ được cài đặt mà còn hoạt động. Bằng chứng có thể là kết quả kiểm thử, báo cáo cấu hình, nhật ký, mẫu giao dịch hoặc xác nhận của control owner. Nếu kiểm soát mới triển khai nhưng chưa được kiểm tra, hồ sơ nên ở trạng thái chờ xác minh.

### 4.3. Biện pháp bù đắp được kết thúc có kiểm soát

Biện pháp bù đắp được dùng trong thời gian ngoại lệ cần được rà soát. Nếu biện pháp đó vẫn cần thiết sau khi yêu cầu gốc được khôi phục, phải chuyển nó thành kiểm soát vận hành chính thức hoặc có quyết định thay thế. Không được gỡ biện pháp bù đắp trước khi kiểm soát chính thức đã hoạt động và được xác minh.

### 4.4. Rủi ro còn lại đã được đánh giá

Risk owner cần xem xét liệu việc khắc phục có làm thay đổi khả năng xảy ra, tác động và mức rủi ro còn lại hay không. Rủi ro còn lại có thể tiếp tục tồn tại và cần được quản lý trong Risk Register riêng.

### 4.5. Quyền tạm thời đã được thu hồi

Nếu ngoại lệ cho phép quyền truy cập, tài khoản, cổng mạng, cấu hình hoặc quy trình đặc biệt, cần xác nhận quyền đó đã được thu hồi hoặc chuyển sang cơ chế chính thức. Không nên chỉ đóng hồ sơ trên hệ thống khi trạng thái kỹ thuật vẫn còn mở.

### 4.6. Hồ sơ và tài liệu liên quan đã được cập nhật

Cập nhật trạng thái ngoại lệ, Risk Register, danh mục kiểm soát, hồ sơ tài sản, kế hoạch xử lý và tài liệu vận hành có liên quan. Nếu có tài liệu tham chiếu đến ngoại lệ cũ, cần đánh dấu trạng thái để người dùng không tiếp tục áp dụng.

### 4.7. Có người xác nhận và quyết định đóng

Xác định người thực hiện, người kiểm tra và người có thẩm quyền xác nhận đóng. Người triển khai không nên tự xác nhận toàn bộ kết quả đối với ngoại lệ có mức rủi ro cao nếu quy trình yêu cầu kiểm tra độc lập.

## 5. Quy trình đóng ngoại lệ từ đầu đến cuối

### Bước 1: Lập danh sách ngoại lệ đến hạn hoặc đủ điều kiện đóng

Theo dõi các ngoại lệ sắp hết hạn, đã hết hạn, đã hoàn tất kế hoạch khắc phục hoặc không còn áp dụng. Xác định hồ sơ cần đóng, gia hạn, thu hồi hoặc chuyển trạng thái khác.

### Bước 2: Xác minh phạm vi và quyết định gốc

Kiểm tra mã ngoại lệ, yêu cầu được miễn trừ, tài sản, hệ thống, đơn vị, chủ sở hữu, điều kiện, ngày hiệu lực và ngày hết hạn. Xác nhận phiên bản quyết định đang áp dụng và mọi thay đổi đã được phê duyệt.

### Bước 3: Xác nhận tình trạng khắc phục

Chủ sở hữu kiểm soát và người thực hiện cung cấp bằng chứng cho thấy yêu cầu gốc đã được đáp ứng hoặc ngoại lệ không còn áp dụng. Nếu kế hoạch chưa hoàn tất, cần ghi rõ phần còn thiếu và đánh giá rủi ro trong thời gian chờ.

### Bước 4: Kiểm tra biện pháp bù đắp và quyền tạm thời

Xác định các biện pháp nào cần tiếp tục, chuyển thành kiểm soát chính thức hoặc được phép gỡ bỏ. Kiểm tra tài khoản, quyền truy cập, quy tắc tường lửa, cấu hình, whitelist hoặc cơ chế đặc biệt được cấp theo ngoại lệ.

### Bước 5: Đánh giá rủi ro còn lại

Risk owner đánh giá lại kịch bản và rủi ro sau khắc phục. Nếu rủi ro vẫn vượt khẩu vị hoặc giới hạn, cần có phương án xử lý hoặc quyết định chấp nhận rủi ro riêng theo đúng thẩm quyền.

### Bước 6: Rà soát nghĩa vụ và hồ sơ liên quan

Kiểm tra yêu cầu pháp lý, hợp đồng, nghĩa vụ thông báo, phát hiện kiểm toán và tài liệu vận hành. Xác định những hồ sơ cần cập nhật, thông báo hoặc lưu trữ.

### Bước 7: Trình xác nhận đóng

Tổng hợp căn cứ, kết quả kiểm tra, rủi ro còn lại, hành động đã hoàn tất và phần việc tiếp tục theo dõi. Trình người có thẩm quyền xác nhận đóng theo ma trận phân quyền.

### Bước 8: Cập nhật trạng thái và thông báo

Sau khi quyết định đóng được ghi nhận, cập nhật hệ thống ngoại lệ và các sổ đăng ký liên quan. Thông báo cho requester, asset owner, control owner, risk owner và đơn vị vận hành bị ảnh hưởng.

### Bước 9: Lưu hồ sơ và theo dõi sau đóng

Lưu toàn bộ bằng chứng, quyết định và lịch sử. Nếu kiểm soát mới cần theo dõi trong một khoảng thời gian, tạo hoặc liên kết hoạt động giám sát sau đóng với owner và lịch rà soát.

Luồng tổng quát:

~~~mermaid
flowchart TD
    A["Ngoại lệ sắp hết hạn hoặc có đề nghị đóng"] --> B["Xác minh quyết định và phạm vi"]
    B --> C["Kiểm tra yêu cầu gốc đã được đáp ứng?"]
    C -->|Đã đáp ứng| D["Kiểm tra kiểm soát và bằng chứng"]
    C -->|Chưa đáp ứng| E["Đánh giá rủi ro và tình trạng hết hạn"]
    D --> F["Rà soát biện pháp bù đắp và quyền tạm thời"]
    F --> G["Đánh giá rủi ro còn lại"]
    G --> H["Trình xác nhận đóng"]
    H -->|Được xác nhận| I["Cập nhật hồ sơ và thông báo"]
    H -->|Chưa đủ căn cứ| J["Bổ sung bằng chứng hoặc tiếp tục xử lý"]
    J --> D
    E --> K{"Có quyết định mới hợp lệ?"}
    K -->|Gia hạn được duyệt| L["Cập nhật thời hạn và theo dõi"]
    K -->|Không| M["Nâng cấp và xử lý vi phạm/gián đoạn"]
    I --> N["Lưu hồ sơ và theo dõi sau đóng"]
~~~

## 6. Xử lý ngoại lệ hết hạn nhưng chưa khắc phục

Đây là tình huống cần được quản trị đặc biệt. Khi ngày hết hạn đã đến, quyền sai khác theo quyết định cũ kết thúc. Nếu yêu cầu gốc vẫn chưa được đáp ứng, tổ chức không nên chuyển hồ sơ sang trạng thái “đã đóng” như thể đã khắc phục.

Cần thực hiện các bước sau:

1. Xác minh ngoại lệ thực sự đã hết hiệu lực và không có quyết định gia hạn mới.
2. Xác định yêu cầu gốc đang bị vi phạm ở phạm vi nào và tài sản nào bị ảnh hưởng.
3. Thông báo ngay cho risk owner, control owner và cấp quản lý theo quy trình.
4. Đánh giá khả năng dừng hoạt động, hạn chế phạm vi hoặc áp dụng biện pháp bù đắp khẩn cấp.
5. Xác định có cần tạo yêu cầu mới hay không; nếu xin gia hạn, phải đánh giá lại và được phê duyệt trước khi tiếp tục dựa vào quyền sai khác.
6. Ghi nhận việc quá hạn, nguyên nhân, thời gian phơi nhiễm và quyết định xử lý.
7. Theo dõi đến khi yêu cầu được đáp ứng hoặc hoạt động được chấm dứt hợp lệ.

Một quyết định gia hạn sau khi ngoại lệ đã hết hạn không nên được dùng để hợp thức hóa ngược khoảng thời gian không có quyền cho phép, trừ khi cơ chế và quy định áp dụng cho phép rõ ràng. Hồ sơ cần giữ đúng lịch sử để có thể giải trình.

Nếu yêu cầu liên quan đến nghĩa vụ bắt buộc, việc chấp nhận rủi ro nội bộ không thể tự động thay thế nghĩa vụ tuân thủ. Cần chuyển pháp chế hoặc chức năng phù hợp xem xét, đồng thời thực hiện hành động cần thiết để giảm thiểu vi phạm và tác động.

## 7. Phân biệt đóng ngoại lệ với đóng rủi ro

Ngoại lệ và rủi ro thường có liên quan nhưng là hai đối tượng quản trị khác nhau.

| Đối tượng | Điều kiện kết thúc | Hồ sơ tiếp tục nếu |
|---|---|---|
| Ngoại lệ | Quyền sai khác đã chấm dứt, kết quả được xác minh và quyết định đóng được ghi nhận | Cần theo dõi nghĩa vụ, hành động hoặc kết quả sau đóng |
| Rủi ro | Rủi ro không còn áp dụng, đã giảm đến mức phù hợp hoặc được xử lý theo tiêu chí đóng của Risk Register | Rủi ro còn lại vẫn cần giám sát hoặc chấp nhận |
| Hành động khắc phục | Tiêu chí nghiệm thu đã đạt và có bằng chứng | Còn phụ thuộc hoặc cần kiểm thử bổ sung |
| Kiểm soát bù đắp | Được thay thế, kết thúc hoặc chuyển thành kiểm soát chính thức theo quyết định | Vẫn cần thiết để duy trì mức bảo vệ |

Ví dụ, ngoại lệ cho phép một máy chủ chưa bật MFA có thể được đóng sau khi MFA đã được triển khai và kiểm tra. Rủi ro chiếm quyền tài khoản vẫn tồn tại ở mức nhất định và tiếp tục được quản lý trong Risk Register. Việc đóng ngoại lệ không tự động đóng rủi ro.

Ngược lại, một ngoại lệ có thể được thu hồi vì tổ chức ngừng dịch vụ. Hồ sơ ngoại lệ kết thúc, nhưng tổ chức vẫn phải xử lý dữ liệu, tài khoản, bản sao lưu và nghĩa vụ còn lại trong quá trình ngừng hệ thống.

## 8. Vai trò và trách nhiệm khi đóng ngoại lệ

| Vai trò | Trách nhiệm |
|---|---|
| Requester — người yêu cầu | Cung cấp thông tin về nhu cầu, tình trạng khắc phục và bằng chứng được yêu cầu |
| Exception owner — chủ sở hữu ngoại lệ | Theo dõi điều kiện, phạm vi, thời hạn và điều phối việc đóng |
| Risk owner — chủ sở hữu rủi ro | Đánh giá rủi ro còn lại, đề xuất xử lý và xác nhận trách nhiệm theo dõi |
| Control owner — chủ sở hữu kiểm soát | Xác minh yêu cầu gốc đã được đáp ứng và kiểm soát hoạt động |
| Asset / system owner | Xác nhận cấu hình, quyền, phạm vi tài sản và thay đổi vận hành |
| Nhóm triển khai | Thực hiện khắc phục, gỡ bỏ quyền tạm thời và cung cấp bằng chứng |
| Bộ phận an ninh thông tin / GRC | Kiểm tra hồ sơ, tính đầy đủ, thời hạn và quy trình phê duyệt |
| Pháp chế / tuân thủ | Xem xét nghĩa vụ pháp lý, hợp đồng và trường hợp hết hạn có nguy cơ vi phạm |
| Approver — người phê duyệt | Xác nhận đóng, thu hồi hoặc quyết định xử lý tiếp theo trong thẩm quyền |
| Kiểm toán nội bộ | Đánh giá độc lập tính đầy đủ và độ tin cậy của hồ sơ khi thuộc phạm vi kiểm toán |

Một người có thể đảm nhiệm nhiều vai trò tùy quy mô tổ chức, nhưng cần xác định rõ ai triển khai, ai kiểm tra và ai phê duyệt. Với ngoại lệ ảnh hưởng tài sản trọng yếu hoặc rủi ro cao, nên có xác minh độc lập phù hợp để tránh tự xác nhận công việc của mình.

## 9. Hồ sơ đóng ngoại lệ cần có những gì?

Hồ sơ đóng cần đủ thông tin để người rà soát có thể hiểu ngoại lệ được tạo ra vì sao, đã kết thúc bằng cách nào và rủi ro còn lại được quản lý ở đâu.

| Trường thông tin | Nội dung cần ghi |
|---|---|
| Exception ID | Mã ngoại lệ duy nhất |
| Thông tin quyết định gốc | Phiên bản, người phê duyệt, ngày hiệu lực và ngày hết hạn |
| Yêu cầu được miễn trừ | Chính sách, tiêu chuẩn, điều khoản hoặc kiểm soát cụ thể |
| Phạm vi | Tài sản, hệ thống, dữ liệu, đơn vị và đối tượng áp dụng |
| Chủ sở hữu | Exception owner, risk owner, control owner và asset owner |
| Kết quả khắc phục | Mô tả hành động đã thực hiện và ngày hoàn thành |
| Bằng chứng xác minh | Kết quả kiểm thử, cấu hình, nhật ký, biên bản hoặc xác nhận |
| Biện pháp bù đắp | Biện pháp đã gỡ bỏ, duy trì hoặc chuyển thành kiểm soát chính thức |
| Quyền tạm thời | Quyền truy cập, cấu hình hoặc điều kiện đặc biệt đã thu hồi/chấm dứt |
| Đánh giá rủi ro | Rủi ro còn lại, chủ sở hữu và hồ sơ Risk Register liên quan |
| Trạng thái tuân thủ | Đáp ứng, chưa đáp ứng, không còn áp dụng hoặc được thay thế |
| Quyết định đóng | Người xác nhận, ngày, căn cứ và điều kiện |
| Thông báo | Người nhận, ngày gửi và nội dung chính |
| Lịch sử | Trạng thái trước/sau, gia hạn, thu hồi và các thay đổi liên quan |

Có thể tách hồ sơ ngoại lệ và hồ sơ bằng chứng trong hệ thống khác nhau, nhưng phải liên kết bằng mã định danh và có quyền truy cập phù hợp. Không nên lưu thông tin nhạy cảm rộng hơn mức cần thiết.

## 10. Xác minh kết quả khắc phục và hiệu lực kiểm soát

Xác minh là phần quan trọng nhất trước khi đóng ngoại lệ. Việc người thực hiện báo hoàn tất chỉ là đầu vào; tổ chức cần kiểm tra kết quả có đáp ứng yêu cầu gốc hay không.

Tùy loại ngoại lệ, có thể sử dụng:

- Kiểm tra cấu hình thực tế trên hệ thống.
- Quét hoặc kiểm thử kỹ thuật để xác nhận kiểm soát.
- Rà soát danh sách tài khoản, quyền và nhóm được cấp.
- Kiểm tra nhật ký để xác nhận hành vi được kiểm soát.
- Kiểm thử quy trình hoặc tình huống vận hành.
- Xác nhận kết quả từ chủ sở hữu dữ liệu hoặc dịch vụ.
- Kiểm tra bằng chứng từ nhà cung cấp hoặc bên độc lập.
- Đối chiếu yêu cầu trong chính sách, tiêu chuẩn và tài liệu kỹ thuật.

Cần phân biệt ba mức:
1. **Đã triển khai:** thay đổi đã được thực hiện.
2. **Đã xác minh:** bằng chứng cho thấy thay đổi đáp ứng tiêu chí đã đặt.
3. **Đang vận hành hiệu quả:** kiểm soát hoạt động trong điều kiện thực tế qua khoảng thời gian hoặc mẫu kiểm tra phù hợp.

Với một số kiểm soát, việc xác minh cấu hình có thể đủ để đóng ngoại lệ. Với kiểm soát phụ thuộc hành vi hoặc quy trình, có thể cần thời gian quan sát hoặc kiểm thử bổ sung. Tiêu chí phải được xác định trước hoặc được người có thẩm quyền chấp thuận; không nên thay đổi tiêu chí sau khi xem kết quả chỉ để đạt trạng thái đóng.

## 11. Quản lý biện pháp bù đắp khi kết thúc ngoại lệ

Biện pháp bù đắp (*compensating control*) được áp dụng để giảm rủi ro trong thời gian yêu cầu gốc chưa thể đáp ứng. Khi đóng ngoại lệ, cần quyết định rõ từng biện pháp:

- **Gỡ bỏ:** nếu biện pháp chỉ cần trong thời gian ngoại lệ và không còn mục đích sau khắc phục.
- **Duy trì:** nếu biện pháp vẫn hữu ích và có thể trở thành một phần của vận hành bình thường.
- **Chuyển thành kiểm soát chính thức:** nếu tổ chức quyết định duy trì biện pháp như một phần của thiết kế kiểm soát.
- **Thay thế:** nếu một kiểm soát mới đáp ứng tốt hơn mục tiêu bảo vệ.
- **Tiếp tục theo dõi có điều kiện:** nếu còn một khoảng chuyển tiếp được phê duyệt và có thời hạn.

Không nên gỡ kiểm soát bù đắp trước khi kiểm soát gốc đã hoạt động và được xác minh. Ngược lại, cũng không nên duy trì một cấu hình tạm thời vô thời hạn mà không có owner, mục đích và đánh giá. Mọi thay đổi phải theo quy trình quản lý thay đổi và được ghi nhận.

## 12. Cập nhật Risk Register và các hồ sơ liên quan

Sau khi đóng ngoại lệ, cần xem xét những bản ghi nào phải được cập nhật. Các đối tượng liên quan có thể gồm:

- Risk Register: cập nhật mức rủi ro, phương án xử lý, residual risk và liên kết ngoại lệ.
- Control Register: cập nhật trạng thái thiết kế, triển khai và hiệu lực kiểm soát.
- Asset Register: cập nhật trạng thái tài sản, chủ sở hữu, cấu hình hoặc phân loại nếu có thay đổi.
- Treatment Plan: đánh dấu hành động hoàn tất sau khi xác minh, hoặc ghi hành động còn tiếp tục.
- Access Register / IAM: thu hồi quyền tạm thời, tài khoản đặc biệt hoặc quyền được cấp theo ngoại lệ.
- Change Management: liên kết thay đổi đã triển khai và kết quả kiểm thử.
- Vendor Register: cập nhật trạng thái khắc phục và bằng chứng của nhà cung cấp.
- Policy / Standard Compliance: cập nhật trạng thái đáp ứng yêu cầu gốc.

Không phải mọi hồ sơ đều cần thay đổi trong mọi trường hợp. Cần ghi rõ bản ghi nào liên quan và ai chịu trách nhiệm cập nhật. Nếu Risk Register vẫn có rủi ro còn lại, phải giữ hồ sơ rủi ro phù hợp thay vì xóa nó khi đóng ngoại lệ.

## 13. Ví dụ: đóng ngoại lệ MFA cho hệ thống cũ

Một đơn vị vận hành hệ thống cũ xử lý dữ liệu khách hàng. Hệ thống chưa hỗ trợ MFA cho tài khoản quản trị nên tổ chức đã phê duyệt ngoại lệ trong 90 ngày. Quyết định yêu cầu giới hạn tài khoản, truy cập qua máy chủ trung gian, giám sát nhật ký và hoàn tất nâng cấp trước ngày hết hạn.

**Chuẩn bị đóng**

Trước ngày hết hạn, exception owner kiểm tra kế hoạch nâng cấp và yêu cầu nhóm kỹ thuật cung cấp:
- Danh sách tài khoản quản trị thuộc phạm vi.
- Cấu hình MFA sau nâng cấp.
- Kết quả kiểm thử đăng nhập và khôi phục tài khoản.
- Nhật ký thay đổi và kết quả quét xác minh.
- Danh sách quyền tạm thời cần thu hồi.

**Xác minh**

Control owner kiểm tra MFA đã được bật cho toàn bộ tài khoản quản trị thuộc phạm vi, thử đăng nhập theo các tình huống đã xác định và đối chiếu danh sách tài khoản. Asset owner xác nhận hệ thống vẫn hoạt động và không có tài khoản quản trị ngoài phạm vi bị bỏ sót.

**Kết thúc biện pháp bù đắp**

Nhóm vận hành xác nhận máy chủ trung gian và giới hạn nguồn truy cập nào chỉ phục vụ ngoại lệ. Nếu các biện pháp này vẫn cần cho bảo vệ hệ thống, chúng được chuyển thành kiểm soát chính thức. Nếu không còn cần, việc gỡ bỏ được thực hiện qua quy trình quản lý thay đổi. Quyền hoặc tài khoản tạm thời được thu hồi và xác minh.

**Đánh giá và phê duyệt đóng**

Risk owner đánh giá lại rủi ro chiếm quyền tài khoản. Rủi ro còn lại được cập nhật vào Risk Register và tiếp tục theo dõi bằng các kiểm soát IAM, giám sát và rà soát quyền. Người có thẩm quyền xem xét bằng chứng, xác nhận yêu cầu gốc đã được đáp ứng và phê duyệt đóng ngoại lệ.

**Cập nhật hồ sơ**

Exception Register ghi trạng thái Closed, ngày đóng, căn cứ, người phê duyệt và liên kết bằng chứng. Risk Register giữ bản ghi rủi ro còn lại. Nhóm vận hành và các bên liên quan nhận thông báo rằng quyền ngoại lệ đã chấm dứt.

Nếu nâng cấp không hoàn tất trước ngày hết hạn, ngoại lệ không được đánh dấu đã khắc phục. Tổ chức phải dừng dựa vào quyền sai khác cũ, đánh giá tác động, áp dụng biện pháp phù hợp và chỉ xem xét một quyết định mới nếu có căn cứ và được phê duyệt đúng thẩm quyền.

## 14. Theo dõi sau khi đóng ngoại lệ

Một số rủi ro có thể chỉ xuất hiện sau khi kiểm soát mới vận hành một thời gian. Vì vậy, đóng hồ sơ cần đi kèm kế hoạch theo dõi khi phù hợp.

Theo dõi sau đóng có thể bao gồm:
- Kiểm tra định kỳ cấu hình hoặc phạm vi kiểm soát mới.
- Theo dõi KRI liên quan đến rủi ro đã phát sinh ngoại lệ.
- Rà soát quyền truy cập và tài khoản đặc biệt.
- Kiểm tra lỗi hoặc sự cố tái diễn.
- Xác nhận biện pháp bù đắp đã được chuyển đổi hoặc gỡ bỏ đúng cách.
- Rà soát hồ sơ rủi ro còn lại và kế hoạch xử lý tiếp theo.

Cần chỉ định owner, thời hạn, tần suất và tiêu chí hoàn tất theo dõi. Nếu xuất hiện bằng chứng cho thấy kiểm soát không hoạt động hoặc yêu cầu gốc chưa thực sự được đáp ứng, tổ chức có thể mở lại hồ sơ ngoại lệ hoặc tạo hồ sơ mới liên kết với hồ sơ cũ theo quy trình.

## 15. Chỉ số đánh giá hiệu quả đóng ngoại lệ

Các chỉ số nên đo tốc độ, chất lượng xác minh, tuân thủ thời hạn và tình trạng rủi ro sau khi đóng.

| Chỉ số | Cách đo tham khảo | Ý nghĩa |
|---|---|---|
| Tỷ lệ ngoại lệ đóng đúng hạn | Số ngoại lệ được đóng trước hoặc đúng hạn / số ngoại lệ đến hạn trong kỳ | Đo khả năng kết thúc ngoại lệ |
| Tỷ lệ ngoại lệ hết hạn chưa xử lý | Số ngoại lệ hết hạn nhưng yêu cầu gốc chưa được đáp ứng / tổng ngoại lệ hết hạn | Phát hiện rủi ro tuân thủ tồn đọng |
| Tỷ lệ đóng có đủ bằng chứng | Hồ sơ đóng đủ bằng chứng / tổng hồ sơ đã đóng | Đo chất lượng hồ sơ |
| Thời gian trung bình từ khắc phục đến đóng | Tổng thời gian từ khi hoàn tất khắc phục đến khi phê duyệt đóng / số hồ sơ | Phát hiện điểm nghẽn xác minh và phê duyệt |
| Tỷ lệ ngoại lệ phải mở lại | Số hồ sơ mở lại / tổng hồ sơ đóng trong kỳ | Đánh giá chất lượng khắc phục và tiêu chí đóng |
| Tỷ lệ quyền tạm thời được thu hồi | Quyền tạm thời đã thu hồi và xác minh / tổng quyền phải thu hồi | Đo mức độ kết thúc quyền sai khác |
| Tỷ lệ rủi ro còn lại được cập nhật | Hồ sơ đóng có liên kết Risk Register được cập nhật / tổng hồ sơ cần cập nhật | Đo tính liên tục của quản trị rủi ro |
| Tỷ lệ gia hạn lặp lại | Ngoại lệ được gia hạn nhiều lần / tổng ngoại lệ đang có hiệu lực | Phát hiện vấn đề kéo dài hoặc kế hoạch khắc phục không thực tế |
| Tỷ lệ thông báo hoàn tất | Hồ sơ có thông báo cho các bên liên quan / tổng hồ sơ đóng | Đo chất lượng phối hợp |

Cần định nghĩa rõ mẫu số, kỳ đo, nguồn dữ liệu và người phụ trách. Ví dụ, tỷ lệ đóng đúng hạn phải tính trên các ngoại lệ đến hạn trong kỳ, đồng thời phân biệt ngoại lệ được đóng sau khắc phục với hồ sơ hết hạn chưa khắc phục. Không nên tăng tỷ lệ đóng bằng cách chuyển hồ sơ chưa được xác minh sang Closed.

## 16. Những sai lầm thường gặp khi đóng ngoại lệ

- **Coi ngày hết hạn là ngày đóng:** quyền ngoại lệ đã hết nhưng yêu cầu gốc vẫn chưa được đáp ứng.
- **Đóng ngay khi người thực hiện báo hoàn tất:** không kiểm tra bằng chứng hoặc hiệu lực kiểm soát.
- **Gỡ biện pháp bù đắp quá sớm:** kiểm soát gốc chưa hoạt động nhưng lớp bảo vệ tạm thời đã bị bỏ.
- **Không thu hồi quyền tạm thời:** hồ sơ đã đóng nhưng quyền truy cập hoặc cấu hình đặc biệt vẫn tồn tại.
- **Đóng ngoại lệ và đóng luôn rủi ro:** bỏ mất rủi ro còn lại cần tiếp tục theo dõi.
- **Không phân biệt gia hạn với đóng:** ngoại lệ tiếp tục được dùng nhưng hồ sơ lại ghi đã đóng.
- **Không lưu lịch sử:** xóa ngày hết hạn cũ hoặc quyết định trước khiến không thể tái dựng quá trình.
- **Không cập nhật hồ sơ liên quan:** Risk Register, Control Register hoặc Access Register vẫn thể hiện trạng thái cũ.
- **Không thông báo cho đơn vị vận hành:** người dùng tiếp tục dựa vào quyền sai khác đã chấm dứt.
- **Đóng không đúng thẩm quyền:** người triển khai tự xác nhận ngoại lệ có rủi ro cao.
- **Không xem xét nghĩa vụ bắt buộc:** chấp nhận nội bộ được dùng để thay thế một yêu cầu không thể miễn trừ.
- **Duy trì ngoại lệ vô thời hạn bằng các lần gia hạn:** không xử lý nguyên nhân gốc và không có kế hoạch kết thúc thực tế.

## 17. Tự kiểm tra trước khi xác nhận đóng ngoại lệ

Trước khi đóng một ngoại lệ, hãy kiểm tra:

1. Quyết định gốc, phạm vi, owner và ngày hết hạn đã được xác minh chưa?
2. Yêu cầu chính sách hoặc tiêu chuẩn được miễn trừ đã được đáp ứng trở lại chưa?
3. Bằng chứng triển khai và kết quả kiểm tra có đủ để xác nhận kiểm soát hoạt động không?
4. Biện pháp bù đắp đã được gỡ bỏ, duy trì hoặc chuyển thành kiểm soát chính thức theo quyết định chưa?
5. Quyền truy cập, cấu hình và cơ chế tạm thời đã được thu hồi hoặc xử lý chưa?
6. Rủi ro còn lại đã được đánh giá và có chủ sở hữu tiếp tục theo dõi chưa?
7. Các nghĩa vụ pháp lý, hợp đồng và phát hiện kiểm toán liên quan đã được xử lý chưa?
8. Risk Register, Control Register, Asset Register và hồ sơ quyền truy cập đã được cập nhật khi cần chưa?
9. Người xác nhận đóng có đúng thẩm quyền và đủ độc lập theo quy trình không?
10. Quyết định, ngày đóng, lý do, bằng chứng và thông báo đã được lưu đầy đủ chưa?

Đóng ngoại lệ là bước xác nhận tổ chức đã kết thúc một quyền sai khác có kiểm soát và xử lý các hệ quả liên quan. Khi yêu cầu gốc được xác minh, quyền tạm thời được chấm dứt, rủi ro còn lại có chủ sở hữu và quyết định đóng có bằng chứng, tổ chức có thể duy trì kỷ luật quản trị ngoại lệ và chứng minh trạng thái tuân thủ một cách đáng tin cậy.
