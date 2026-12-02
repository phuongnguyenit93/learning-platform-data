# Ngoại lệ chính sách có chủ sở hữu, thời hạn và biện pháp bù đắp

Chính sách xác thực đa yếu tố (Multi-Factor Authentication – **MFA**) đặt ra mức bảo vệ tối thiểu cho tài khoản và tài nguyên. Tuy nhiên, tổ chức có thể gặp thiết bị không hỗ trợ phương thức đã chọn, ứng dụng cũ chưa tích hợp được nhà cung cấp danh tính, người dùng mất thiết bị xác thực hoặc sự cố làm gián đoạn đăng nhập. Khi đó, lựa chọn đúng không phải là **tắt MFA vô thời hạn** hay “cho phép ngoại lệ bằng một email”, mà là quản lý **ngoại lệ chính sách** như một quyết định rủi ro có thể kiểm toán.

Một ngoại lệ tốt phải trả lời được bốn câu hỏi: **Ai chịu trách nhiệm? Được phép sai khác chính sách ở đâu? Đến khi nào? Trong thời gian đó rủi ro được giảm và giám sát ra sao?** Nếu thiếu một trong các câu trả lời, ngoại lệ dễ biến thành con đường truy cập yếu tồn tại lâu hơn cả lý do ban đầu.

Bài thuộc chương **Lựa chọn phương thức và chính sách** của nội dung **bảo mật xác thực đa yếu tố**. Kiến thức áp dụng chung cho tài khoản cá nhân, nhân viên, đối tác, hệ thống quản trị và dịch vụ trực tuyến; không phụ thuộc ngôn ngữ lập trình, hệ điều hành hay nhà cung cấp MFA.

> **Nguyên tắc:** Ngoại lệ là **sự chấp thuận có giới hạn đối với rủi ro còn lại**, không phải bằng chứng rằng phương thức yếu đã trở thành MFA mạnh. Một phương án bù đắp có thể giảm rủi ro nhưng không tự biến luồng một yếu tố thành luồng đáp ứng yêu cầu đa yếu tố hoặc một mức bảo đảm theo tiêu chuẩn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **chính sách chuẩn**, **phương thức thay thế hợp lệ**, **ngoại lệ**, **miễn trừ không thời hạn** và **quy trình ứng cứu khẩn cấp**.
- Xác định khi nào nên cấp ngoại lệ, khi nào phải từ chối và khi nào có thể dùng **một phương thức MFA khác vẫn đáp ứng chính sách**.
- Thiết kế hồ sơ ngoại lệ có **chủ sở hữu rủi ro, người phê duyệt, phạm vi, thời hạn, điều kiện kết thúc và biện pháp bù đắp**.
- Chọn biện pháp giảm thiểu phù hợp với nguyên nhân ngoại lệ: hạn chế quyền, mạng, thiết bị, phiên, dữ liệu, giám sát và kiểm soát thủ công.
- Đánh giá các ca thực tế: thiết bị xác thực bị mất, ứng dụng cũ, người dùng cần hỗ trợ tiếp cận, đối tác chưa sẵn sàng, sự cố IdP và tài khoản khẩn cấp.
- Xử lý **hết hạn, gia hạn, thu hồi sớm**, trường hợp kiểm soát bù đắp thất bại và yêu cầu kiểm toán.
- Biết vì sao **SMS/thoại bị hạn chế theo NIST** cần đánh giá rủi ro và lộ trình chuyển đổi, không được mô tả là chống phishing.
- Tạo một **mẫu đề nghị ngoại lệ** và checklist đủ chi tiết để người khác xem xét, kiểm thử, đóng hồ sơ.

## 2. Chính sách chuẩn là điểm xuất phát

Ngoại lệ chỉ có ý nghĩa khi tổ chức đã xác định **mức bảo vệ mặc định**. Chẳng hạn:

| Nhóm truy cập | Chính sách chuẩn minh họa | Mục đích |
| --- | --- | --- |
| Tài khoản nhân viên thông thường | MFA trên dịch vụ được bảo vệ qua hệ thống danh tính tập trung | Giảm rủi ro từ mật khẩu bị lộ |
| Tài khoản quản trị | Phương thức **chống phishing** như FIDO2/WebAuthn được xác minh đúng | Bảo vệ quyền thay đổi hệ thống trọng yếu |
| Thao tác nhạy cảm | Xác thực lại/step-up theo mức bảo đảm yêu cầu | Hạn chế lạm dụng phiên đăng nhập cũ |
| Nhà thầu/đối tác | MFA tương đương mức được quy định, phạm vi quyền tối thiểu | Giảm rủi ro từ thiết bị và miền quản lý khác |
| Khôi phục tài khoản | Xác minh đủ mạnh, có kiểm toán và bảo vệ việc thêm/xóa yếu tố | Tránh đường vòng bỏ MFA |
| Tài khoản phi con người | Cơ chế xác thực máy, quản lý khóa/secret phù hợp | Bảo vệ workload, không áp cơ học quy trình MFA cho con người |

Các dòng trên là **ví dụ về chính sách**, không phải mặc định bắt buộc đối với mọi tổ chức. Một tổ chức cần xác định rõ tài nguyên, mức bảo đảm, yêu cầu pháp lý, phương thức được phép và đơn vị phê duyệt trước khi tạo cơ chế ngoại lệ.

**Sai lầm thường gặp:** ghi “Tất cả phải bật MFA” nhưng không nói ứng dụng nào, ai có quyền phê duyệt trường hợp đặc biệt, cách khôi phục khi mất thiết bị và việc kiểm tra đường đăng nhập cũ. Khi thiếu định nghĩa, ngoại lệ sẽ được quyết định tùy tiện.

## 3. Ngoại lệ khác phương thức thay thế hợp lệ

Không phải tình huống sử dụng một phương thức khác với phương thức ưu tiên đều là **ngoại lệ chính sách**.

| Tình huống | Phân loại đúng | Cách xử lý |
| --- | --- | --- |
| Người không dùng được sinh trắc chuyển sang passkey có PIN, vẫn đạt mức bảo đảm yêu cầu | **Phương thức thay thế hợp lệ** | Hỗ trợ sử dụng, không cần hạ chính sách |
| Máy làm việc không dùng được passkey đồng bộ nhưng sử dụng khóa FIDO phần cứng đạt yêu cầu | **Phương thức tương đương** | Cho phép theo danh mục approved methods |
| Tạm dùng TOTP khi chính sách bắt buộc MFA chống phishing | **Sai khác chính sách** | Cần đánh giá ngoại lệ, kiểm soát bù đắp, thời hạn chuyển đổi |
| Một ứng dụng cho đăng nhập chỉ bằng mật khẩu dù chính sách bắt buộc MFA | **Ngoại lệ rủi ro cao hoặc không được chấp nhận** | Ưu tiên chặn đường trực tiếp/tích hợp MFA; chỉ xem ngoại lệ nếu chính sách cho phép |
| Mất khóa, dùng phương án khôi phục đã được phê duyệt và đạt mức bảo đảm tương ứng | **Quy trình khôi phục hợp lệ** | Thực hiện theo quy trình, không tự hạ chuẩn |
| Mất khóa, bộ phận hỗ trợ đề nghị bỏ MFA nhiều tháng | **Ngoại lệ không giới hạn và nguy hiểm** | Từ chối; cung cấp đường khôi phục an toàn và có hạn |
| Ứng dụng máy–máy dùng chứng thư/managed identity | **Chính sách danh tính phi con người riêng** | Không gọi mọi máy không dùng OTP là “ngoại lệ MFA” |

**Câu hỏi quyết định:** Phương pháp thay thế có **thực sự đạt yêu cầu bảo đảm của chính sách** hay chỉ thuận tiện hơn? Nếu đạt, nên hỗ trợ nó như một lựa chọn chính thức. Nếu không đạt, phải đối xử như quyết định chấp nhận **rủi ro còn lại**, không gắn nhãn “đã tuân thủ”.

## 4. Ba điều kiện không được bỏ qua

Một ngoại lệ có thể được xem xét khi đồng thời có:

1. **Lý do chính đáng, có thể kiểm tra:** giới hạn kỹ thuật, sự cố tạm thời, yêu cầu tiếp cận hoặc ràng buộc vận hành; không chỉ vì người dùng thấy MFA bất tiện.
2. **Phạm vi và thời hạn hữu hạn:** gắn với tài khoản, ứng dụng, nhóm quyền, thiết bị, phương thức hoặc thời điểm cụ thể.
3. **Quyền phê duyệt và kiểm soát rủi ro:** có người chấp nhận rủi ro đúng thẩm quyền, biện pháp bù đắp hoạt động được, phương án thoát ngoại lệ.

Ngoài ra, cần xác minh không có quy định pháp lý, hợp đồng hoặc yêu cầu tuân thủ nào **cấm việc hạ bảo đảm**. Người có thẩm quyền trong nội bộ không thể “phê duyệt” để biến một luồng không đạt yêu cầu bắt buộc thành đạt chuẩn.

**Nếu rủi ro không chấp nhận được, quyết định đúng là không cấp ngoại lệ**, dù có yêu cầu kinh doanh khẩn cấp. Khi đó cần thay đổi cách cung cấp dịch vụ: giới hạn tài nguyên, dùng hệ thống thay thế hoặc lùi triển khai.

## 5. Ai chịu trách nhiệm với ngoại lệ?

Từ “đã được Security đồng ý” chưa đủ. Mỗi ngoại lệ phải có **một chủ sở hữu rủi ro được chỉ định** và luồng phê duyệt có trách nhiệm rõ.

| Vai trò | Trách nhiệm |
| --- | --- |
| **Người yêu cầu** | Mô tả vướng mắc, phạm vi cần truy cập, lý do không dùng được phương thức chuẩn |
| **Chủ sở hữu hệ thống/tài nguyên** | Xác nhận nhu cầu, phân loại dữ liệu và quyền tối thiểu cần cấp |
| **Chủ sở hữu rủi ro** | Chịu trách nhiệm về tác động kinh doanh, quyết định chấp nhận rủi ro trong thẩm quyền |
| **Bộ phận bảo mật** | Đánh giá threat model, đề xuất kiểm soát và nêu rõ phần rủi ro còn lại |
| **Đội danh tính/vận hành (IAM/IT)** | Triển khai cấu hình đúng phạm vi, gắn lịch hết hạn và kiểm tra hiệu lực |
| **Người phê duyệt được ủy quyền** | Phê duyệt/từ chối theo ngưỡng rủi ro và chính sách; có thể trùng chủ sở hữu rủi ro nếu tổ chức quy định |
| **Kiểm toán/tuân thủ** | Rà soát bằng chứng, chu kỳ và các trường hợp tồn đọng theo vai trò độc lập |

**Không để người hưởng ngoại lệ tự phê duyệt toàn bộ** khi có xung đột lợi ích. Với tài khoản đặc quyền hoặc hệ thống rất nhạy cảm, nên yêu cầu phê duyệt tách biệt giữa chủ sở hữu hệ thống và người chịu trách nhiệm an ninh/rủi ro.

Chủ sở hữu phải là **vai trò hoặc người cụ thể có thể liên hệ và chịu trách nhiệm**. Một nhóm chung không có người nhận xử lý chưa đủ tốt để bảo đảm ngoại lệ sẽ được thu hồi đúng hạn.

## 6. Hồ sơ ngoại lệ tối thiểu phải có gì?

| Trường | Yêu cầu nội dung | Câu hỏi kiểm tra |
| --- | --- | --- |
| **Exception ID** | Mã duy nhất, liên kết ticket/thay đổi | Có truy vết được từ hệ thống chính sách? |
| **Baseline policy** | Điều khoản MFA bình thường đang áp dụng | Chính xác quy tắc nào bị sai khác? |
| **Lý do** | Vấn đề kỹ thuật/nghiệp vụ có bằng chứng | Vì sao không áp được phương pháp chuẩn? |
| **Scope** | Danh tính, nhóm, tài nguyên, quyền, vị trí/thiết bị nếu có | Có thu hẹp đến mức cần thiết không? |
| **Chủ sở hữu rủi ro** | Tên/vai trò và đơn vị chịu trách nhiệm | Ai chịu hậu quả và quyết định xử lý? |
| **Review & approval** | Người đánh giá, người phê duyệt, dấu thời gian | Đúng thẩm quyền và không tự phê duyệt? |
| **Tác động & threat** | Kịch bản đe dọa khi hạ MFA | Tài sản nào có thể bị chiếm? |
| **Residual risk** | Rủi ro sau khi đã xét các kiểm soát | Có trong ngưỡng chấp nhận được? |
| **Compensating controls** | Kiểm soát cụ thể, ai vận hành, bằng chứng | Đã bật và thử, hay chỉ dự kiến? |
| **Start / expires at** | Thời điểm hiệu lực và kết thúc, cùng múi giờ | Có cơ chế hết hạn/thu hồi không? |
| **Điều kiện thu hồi sớm** | Sự cố, thay đổi vai trò, phát hiện hành vi lạ | Khi nào phải chấm dứt trước hạn? |
| **Exit plan** | Sửa hệ thống, cấp thiết bị, chuyển phương thức | Làm gì để không cần ngoại lệ nữa? |
| **Monitoring & evidence** | Alert/log/biên bản rà soát | Ai kiểm tra trong thời gian có hiệu lực? |

**Nên tách yêu cầu khỏi phê duyệt.** Người yêu cầu có thể điền biểu mẫu, nhưng người có quyền chấp nhận rủi ro phải kiểm tra và ghi quyết định của mình.

### Bản ghi mẫu – chỉ để học tập

```text
Exception ID: MFA-EX-2030-014
Policy deviation: Bắt buộc FIDO2 cho truy cập quản trị
Reason: Chưa cấp được khóa mới sau khi thiết bị cũ bị hỏng
Scope: 01 tài khoản quản trị định danh; chỉ hệ thống báo cáo nội bộ
Access rights: Chỉ đọc, không xuất dữ liệu hàng loạt, không đổi quyền
Compensating controls:
  - Môi trường truy cập đã quản lý, có kiểm tra tình trạng thiết bị
  - Chỉ kết nối qua cổng được kiểm soát; không có đường đăng nhập trực tiếp
  - Quyền tạm thời, giám sát đăng nhập và cảnh báo thao tác bất thường
Risk owner: Chủ sở hữu hệ thống báo cáo
Security reviewer: Nhóm an ninh danh tính
Approver: Người chấp nhận rủi ro được ủy quyền
Valid from: 2030-04-02 08:00 UTC
Expires at: 2030-04-04 08:00 UTC
Exit criterion: Đăng ký được khóa FIDO2 mới, test thành công, thu hồi chính sách tạm
Early revoke: Phát hiện sự cố, sai khác thiết bị, đổi vai trò hoặc mất kiểm soát
Evidence: ID phê duyệt, cấu hình thực tế, test access, log, ticket kết thúc
```

Thời gian và mã ở trên **đều là dữ liệu minh họa**, không phải quy định thời hạn chung. Trong thực tế cần ghi ngày/giờ chính xác theo chính sách tổ chức.

## 7. Quy trình xử lý ngoại lệ từ đầu đến cuối

```mermaid
flowchart TD
    A["Yêu cầu ngoại lệ"] --> B{"Có phương thức thay thế đạt policy?"}
    B -->|"Có"| C["Cấp phương thức hợp lệ; không hạ chuẩn"]
    B -->|"Không"| D["Định nghĩa scope + threat + thời hạn"]
    D --> E{"Rủi ro và luật có cho phép?"}
    E -->|"Không"| F["Từ chối / thay phương án nghiệp vụ"]
    E -->|"Có"| G["Chọn kiểm soát bù đắp + owner"]
    G --> H{"Phê duyệt đúng thẩm quyền?"}
    H -->|"Không"| F
    H -->|"Có"| I["Triển khai hẹp + kiểm chứng"]
    I --> J["Giám sát, rà soát, cảnh báo gần hết hạn"]
    J --> K{"Đạt exit criterion hoặc hết hạn?"}
    K -->|"Chưa"| J
    K -->|"Rồi"| L["Thu hồi ngoại lệ, kiểm chứng, đóng hồ sơ"]
```

Các bước thực hành:

1. **Tiếp nhận:** nhận đề nghị bằng kênh có kiểm toán, không xử lý bằng tin nhắn riêng thiếu dấu vết.
2. **Kiểm tra phương án chuẩn:** ưu tiên khóa dự phòng, passkey có PIN, phương thức MFA khác **vẫn đạt bảo đảm** hoặc khôi phục chính thức.
3. **Phân tích rủi ro:** xác định tài sản, kịch bản lạm dụng và phạm vi ảnh hưởng.
4. **Thiết kế bù đắp:** chọn kiểm soát chống được mối đe dọa trọng tâm, không chỉ thêm một thủ tục hình thức.
5. **Phê duyệt:** người có trách nhiệm chấp nhận rủi ro ký/ghi quyết định, nêu điều kiện bắt buộc.
6. **Thực thi:** tạo nhóm/policy/giấy phép truy cập riêng có hạn; tránh sửa chính sách gốc của tất cả người dùng.
7. **Xác minh:** thử rằng chỉ scope đã duyệt nhận ngoại lệ; phần còn lại vẫn bị yêu cầu MFA.
8. **Giám sát:** lưu event, theo dõi bất thường và chuẩn bị phương thức chuẩn thay thế.
9. **Kết thúc:** hết hạn/thu hồi sớm, kiểm tra đường đăng nhập yếu đã đóng, xác nhận người dùng dùng được phương thức chuẩn.

**Ngoại lệ không nên có hiệu lực trước khi kiểm soát bù đắp quan trọng được triển khai và kiểm chứng**, trừ quy trình khẩn cấp đã được định nghĩa riêng với thẩm quyền rõ ràng.

## 8. Phạm vi nhỏ nhất mới là phạm vi hợp lý

Một ngoại lệ tốt có thể thu hẹp theo nhiều chiều:

| Chiều | Phạm vi nên xác định |
| --- | --- |
| **Danh tính** | Tài khoản cụ thể, không cả phòng ban nếu chỉ một người gặp vấn đề |
| **Vai trò** | Read-only hoặc chức năng tối thiểu, không toàn quyền quản trị |
| **Tài nguyên** | Ứng dụng/trang nghiệp vụ cụ thể, không tất cả hệ thống SSO |
| **Thiết bị** | Thiết bị được quản lý, biết trạng thái bảo mật khi có khả năng |
| **Mạng** | Qua cổng truy cập bảo vệ hoặc môi trường cô lập khi thích hợp |
| **Thời gian** | Chỉ trong cửa sổ cần thiết, có giờ kết thúc |
| **Hành động** | Chặn thay MFA, thay email, thêm người dùng, xuất dữ liệu nếu không cần |
| **Kênh** | Không mở đường đăng nhập trực tiếp hoặc giao thức cũ ngoài cơ chế kiểm soát |

**Giới hạn theo IP hoặc thiết bị không thay thế MFA.** Các tín hiệu có thể bị thay đổi, giả mạo hoặc cùng bị chiếm quyền. Chúng là một lớp giảm rủi ro, không phải chứng minh danh tính đủ mạnh.

Một ngoại lệ cấp cho **toàn bộ chính sách đăng nhập** chỉ vì một ứng dụng cũ thường tạo bề mặt tấn công rộng hơn nhu cầu thực.

## 9. Thời hạn: ngày hết hạn phải có tác dụng thật

**Time-boxed exception** có ít nhất ba thời điểm:

- **Bắt đầu:** ngoại lệ được phép có hiệu lực sau phê duyệt và kiểm tra kỹ thuật.
- **Nhắc rà soát:** mốc trước khi hết hạn để chủ sở hữu hoàn thành phương án thay thế.
- **Kết thúc:** thời điểm chính sách tạm hết hiệu lực và truy cập quay về trạng thái chuẩn, hoặc bị chặn nếu chưa đạt.

Không có thời hạn “chuẩn toàn cầu”. Tổ chức có thể quy định theo loại rủi ro: ví dụ một **sự cố ngắn** chỉ vài giờ, một **đợt chuyển đổi** có các mốc tuần, một **ứng dụng legacy** có milestone từng giai đoạn. Các khoảng này phải do chính sách và thẩm quyền quyết định.

### Điều gì xảy ra khi hết hạn?

1. **Ngừng hiệu lực ngoại lệ** bằng khả năng cấu hình/automation thích hợp; không chỉ thay nhãn ticket thành “expired”.
2. Kiểm tra danh tính không còn nằm trong nhóm bypass, policy tạm hoặc danh sách cho phép.
3. Nếu người dùng chưa có phương thức hợp lệ, **chặn truy cập rủi ro**, đồng thời cung cấp kênh hỗ trợ/khôi phục đã được phê duyệt.
4. Ghi event kết thúc, người thực hiện, tình trạng access và bằng chứng.
5. Xác định còn session/token phát hành trong thời kỳ ngoại lệ không; thu hồi hoặc buộc xác thực lại khi chính sách yêu cầu.

**Đừng cho phép ngoại lệ tự động gia hạn vô hạn.** Nếu cần kéo dài, đó phải là **một quyết định rủi ro mới** dựa trên thực trạng, số lần gia hạn và việc thực thi kế hoạch thoát.

## 10. Biện pháp bù đắp là gì, và không phải gì?

**Biện pháp bù đắp (compensating control)** là kiểm soát bổ sung hoặc thay thế nhằm **giảm một rủi ro cụ thể** khi chưa thể áp dụng kiểm soát chuẩn. Trong bối cảnh ngoại lệ MFA, chúng có thể giảm xác suất hoặc tác động của chiếm tài khoản, nhưng **không nhất thiết tạo ra yếu tố xác thực thứ hai**.

Một kiểm soát đáng dùng phải có:

- **Mối đe dọa mục tiêu:** nó làm khó bước tấn công nào?
- **Cách hoạt động:** thực thi bằng hệ thống/quy trình nào, ở đâu?
- **Người chịu trách nhiệm:** ai bật, giám sát và xử lý thất bại?
- **Bằng chứng kiểm thử:** kiểm soát có thực sự chặn được tình huống không?
- **Giới hạn:** nó không bảo vệ được điều gì?

Ví dụ “Chỉ dùng VPN” **chưa đủ** nếu VPN cũng chỉ dùng mật khẩu hoặc tài khoản bị chiếm; kẻ tấn công có thể truy cập cùng đường đó. “Theo dõi log” là kiểm soát **phát hiện**, không tự ngăn đăng nhập trái phép.

## 11. Danh mục kiểm soát bù đắp theo lớp phòng thủ

| Lớp | Kiểm soát có thể cân nhắc | Tác dụng | Giới hạn |
| --- | --- | --- | --- |
| **Phương thức xác thực** | Dùng phương thức MFA khác đã được chấp nhận; bước xác thực mạnh hơn ở gateway | Giữ hoặc nâng bảo đảm tại cửa truy cập | Nếu đáp ứng hoàn toàn policy, có thể không cần ngoại lệ |
| **Danh tính** | Tài khoản riêng ngắn hạn, cấm tài khoản dùng chung, không cấp đặc quyền không cần | Thu hẹp phạm vi chiếm tài khoản | Tài khoản vẫn có thể bị chiếm |
| **Quyền truy cập** | RBAC tối thiểu, read-only, JIT/JEA, phê duyệt thao tác nhạy cảm | Giảm tác động khi bị lạm dụng | Không tự chứng minh người dùng là ai |
| **Thiết bị** | Chỉ thiết bị do tổ chức quản lý, mã hóa ổ đĩa, khóa màn hình, kiểm tra tình trạng bảo mật | Giảm nguy cơ từ thiết bị mất kiểm soát | Thiết bị hợp lệ vẫn có thể bị mã độc |
| **Đường kết nối** | Access proxy có xác thực, phân đoạn mạng, hạn chế nguồn kết nối | Giảm bề mặt Internet trực tiếp | Mở nhiều đường đăng nhập có thể vô hiệu hóa proxy |
| **Phiên** | Session ngắn hơn, xác thực lại cho bước nhạy cảm, thu hồi phiên | Giảm thời gian khai thác phiên | Không ngăn mọi lạm dụng trong phiên còn sống |
| **Dữ liệu** | Chặn export, hạn chế tải số lượng lớn, ẩn dữ liệu đặc biệt | Giảm thiệt hại | Không sửa được lỗi xác thực gốc |
| **Phát hiện** | Giám sát login, thao tác quản trị, cảnh báo bất thường, on-call | Giảm thời gian phát hiện và ứng cứu | Cảnh báo không kịp thời vẫn gây tổn thất |
| **Quy trình** | Dual approval, kiểm tra thủ công, nhắc hạn, review hằng ngày | Hạn chế sai sót/lạm quyền | Phụ thuộc con người; phải có bằng chứng thực thi |

**Chọn theo threat model**, không yêu cầu tất cả mọi tài khoản phải có cùng một “combo bù đắp”. Ví dụ tài khoản read-only của một cổng báo cáo cần bù đắp khác với tài khoản có quyền thay cấu hình IdP.

## 12. Đối chiếu rủi ro với bù đắp có thể kiểm chứng

| Ngoại lệ/rủi ro | Bù đắp phù hợp hơn | Cần xác minh |
| --- | --- | --- |
| Tạm không dùng được khóa FIDO, dùng TOTP | Giới hạn quyền, thiết bị được quản lý, giám sát login, hạn ngắn, cấp khóa mới | TOTP vẫn được yêu cầu, không hạ về mật khẩu đơn |
| Legacy app chưa có MFA | SSO/access gateway có MFA, **đóng truy cập trực tiếp**, phân đoạn và log | Không còn đường bypass gateway |
| Tài khoản tạm chỉ dùng một yếu tố | Hạn phạm vi rất chặt, access có kiểm soát, giám sát và exit date; từ chối nếu rủi ro cao | Không thể đi vào tài nguyên ngoài scope |
| SMS do thiết bị không hỗ trợ FIDO | Cung cấp lựa chọn không bị hạn chế, chống đổi số trái phép, cảnh báo SIM swap khi có tín hiệu | Có kế hoạch chuyển đổi; không gọi SMS chống phishing |
| Vendor cần truy cập ngắn | Danh tính riêng, quyền JIT, access proxy, session recording phù hợp, log | Hết thời hạn thì quyền và phiên không còn hiệu lực |
| Sự cố IdP | Kế hoạch khôi phục/BCP đã duyệt, tài khoản khẩn cấp kiểm soát đặc biệt, alert | Không mở bypass toàn hệ thống kéo dài |
| Người dùng không thể dùng sinh trắc | Passkey có PIN/khóa phần cứng tương đương | Đạt policy mà không phải hạ chuẩn |
| Help desk cần reset MFA | Quy trình xác minh độc lập, giới hạn quyền, phê duyệt và thông báo | Không thể reset chỉ dựa thông tin công khai |

**Nếu không có bù đắp thực tế hoặc không xác minh được bù đắp**, không nên gắn nhãn “risk mitigated”. Ghi rõ mức rủi ro còn lại hoặc từ chối ngoại lệ.

## 13. SMS, thoại và phương thức bị hạn chế

Theo **NIST SP 800-63B-4**, sử dụng mạng điện thoại công cộng (**PSTN**, như SMS/thoại) cho xác thực ngoài băng là **restricted authenticator**. Khái niệm *restricted* **không đồng nghĩa mọi SMS đều bị cấm**, nhưng tổ chức chấp nhận nó phải đánh giá rủi ro, cung cấp phương thức **không bị hạn chế** có thể đáp ứng AAL yêu cầu, thông báo cho người dùng về rủi ro và có **kế hoạch chuyển đổi**.

Những rủi ro đặc trưng: SIM swap, chuyển mạng giữ số, đổi chủ số điện thoại, phishing thời gian thực và phụ thuộc hạ tầng viễn thông.

### Bài học cho người quản lý ngoại lệ

- Nếu chính sách yêu cầu **FIDO2 chống phishing**, tạm dùng SMS hoặc TOTP **không được mô tả là đạt chính sách đó**.
- Nếu một phương thức restricted vẫn được cho phép trong kiến trúc xác thực đã đánh giá rủi ro, phải quản lý theo **đúng yêu cầu tiêu chuẩn** và thẩm quyền tổ chức, không cứ thấy “restricted” là tự động cấp ngoại lệ.
- Khi mức bảo đảm hoặc quy định không cho phép, **không phê duyệt ngoại lệ** chỉ vì người dùng chưa có thiết bị tương thích.
- Nên cung cấp phương thức thay thế có khả năng tiếp cận tốt, ví dụ khóa bảo mật có PIN hoặc passkey phù hợp.

Tham khảo [NIST SP 800-63B-4 – Restricted Authenticators](https://pages.nist.gov/800-63-4/sp800-63b.html#restricted-authenticators).

## 14. Trường hợp 1: mất khóa FIDO2 hoặc đổi thiết bị

**Tình huống:** một nhân viên có quyền truy cập quan trọng làm mất khóa FIDO, không thể đăng nhập. Chính sách yêu cầu xác thực chống phishing.

**Thứ tự giải pháp nên chọn:**

1. Dùng **khóa hoặc passkey dự phòng đã đăng ký** đạt yêu cầu.
2. Nếu không có, sử dụng **quy trình khôi phục danh tính/chứng minh quyền sở hữu** được phê duyệt, với bảo vệ tương xứng.
3. Cấp authenticator mới; yêu cầu người dùng kiểm tra, đăng ký, thử đăng nhập và **thu hồi khóa cũ** khi nghi mất/chiếm.
4. Chỉ khi thật cần và chính sách cho phép, mở **ngoại lệ tạm** cho một phần quyền, có giám sát và thời hạn rõ.

**Không nên:** gửi email “bỏ MFA cho tài khoản này đến khi có thiết bị mới”, mở toàn bộ quyền hoặc cho người dùng tự gắn khóa mới chỉ bằng một phiên cũ không đủ bảo đảm.

### Quyết định khi tài khoản có quyền cao

Với quyền đổi chính sách danh tính hoặc dữ liệu nhạy cảm, việc dùng một phương thức yếu hơn có thể tạo rủi ro không chấp nhận được. Giải pháp có thể là **tạm chuyển công việc tới người đã có MFA đúng chuẩn**, không hạ yêu cầu xác thực cho người mất khóa.

## 15. Trường hợp 2: ứng dụng cũ không hỗ trợ MFA

**Tình huống:** một công cụ nội bộ chỉ có username/password và chưa hỗ trợ SSO. Đội nghiệp vụ đề nghị “ngoại lệ vĩnh viễn vì không sửa được ứng dụng”.

### Phương án theo thứ tự ưu tiên

1. **Bỏ ứng dụng hoặc nâng cấp** sang bản có khả năng tích hợp bảo mật hiện đại.
2. Đưa ứng dụng sau **cổng truy cập/identity-aware proxy** thực thi MFA trước khi mở quyền, nếu kiến trúc cho phép.
3. **Đóng đường truy cập trực tiếp**; nếu vẫn vào được bằng URL/port khác không qua cổng, biện pháp MFA ở gateway không bảo vệ đầy đủ.
4. Nếu không thể nâng hoặc đặt gateway, **thu hẹp đối tượng và quyền**, chỉ cho phép từ môi trường được kiểm soát, tăng giám sát và lên kế hoạch chấm dứt.
5. Từ chối truy cập đối với tài nguyên nhạy cảm nếu residual risk vượt ngưỡng.

### Hồ sơ cần đặc biệt nêu

- Ngày hết hỗ trợ của ứng dụng, kế hoạch nâng cấp/thay thế và người chịu trách nhiệm.
- Kiểu dữ liệu/quyền mà ứng dụng tiếp cận.
- Các giao thức hoặc endpoint đăng nhập trực tiếp còn hoạt động.
- Bằng chứng gateway thật sự **enforce MFA** và không có bypass.
- Mốc chuyển đổi, review và ngày thu hồi ngoại lệ.

**Ngoại lệ cho legacy không đồng nghĩa “để đó đến khi có dự án mới”.** Cần milestone cụ thể có thể đo và kiểm toán.

## 16. Trường hợp 3: tài khoản khẩn cấp (*break-glass*)

**Break-glass** là khả năng truy cập khẩn cấp khi cơ chế quản lý danh tính hoặc đường xác thực thông thường gặp sự cố nghiêm trọng. Nó **không phải tài khoản “không cần MFA cho tiện”**.

Một thiết kế cần xem:

- Tài khoản khẩn cấp **ít nhất có thể**, dùng đúng mục đích phục hồi.
- Phương thức xác thực khả dụng khi thành phần bình thường gặp sự cố, nhưng vẫn được bảo vệ mạnh nếu kỹ thuật cho phép.
- **Bảo quản credential và thiết bị** theo cơ chế hai người kiểm soát hoặc phân chia trách nhiệm khi phù hợp.
- Truy cập qua quy trình được phê duyệt, có chỉ định người kích hoạt và người nhận giám sát.
- Cảnh báo **ngay khi tài khoản được dùng**, log tập trung và rà soát sau sự kiện.
- Giới hạn thời gian sử dụng; thu hồi phiên, quay lại trạng thái dự phòng, thay secret nếu có nguy cơ lộ.
- **Diễn tập định kỳ** để bảo đảm vẫn dùng được khi xảy ra sự cố thật.

Nếu vì yêu cầu sống còn mà tổ chức duy trì một đường khẩn cấp khác chuẩn MFA, đường đó cần được xem là **rủi ro đặc biệt được phê duyệt và giám sát liên tục**, không phải cách cấp ngoại lệ phổ thông cho nhiều nhân viên.

## 17. Trường hợp 4: khôi phục tài khoản và bộ phận hỗ trợ

**Khôi phục tài khoản** là một điểm tấn công vì người dùng có thể không còn dùng được yếu tố hiện hữu. Nhưng việc xác minh qua help desk không thể tự biến thành một ngoại lệ không giới hạn.

### Quy trình hợp lý

- Xác định tình trạng: quên PIN, mất thiết bị, hỏng khóa, mất số điện thoại hay nghi chiếm tài khoản.
- Dùng phương thức dự phòng và **quy trình xác minh đã được công bố**, không chỉ dựa vào ngày sinh, tên phòng ban hoặc thông tin công khai.
- Phân quyền hạn chế cho người có thể reset MFA, có phê duyệt tách biệt cho tài khoản nhạy cảm khi cần.
- Ghi ticket, thời điểm, người xử lý và lý do; không ghi mã OTP, seed hoặc recovery code.
- Sau reset, **đăng ký yếu tố mới**, thông báo qua kênh tin cậy và đánh giá session/token cũ.
- Nếu phải cấp quyền tạm, tạo ngoại lệ riêng **có hạn, có owner và bù đắp**, không mặc định bỏ MFA cho mọi lần đăng nhập tiếp theo.

**Phân biệt:** khôi phục đúng chính sách có thể hoàn thành mà **không cần ngoại lệ**. Chỉ khi quy trình buộc phải chấp nhận một mức bảo vệ thấp hơn baseline, mới cần bản ghi ngoại lệ và quyết định rủi ro theo quy định.

## 18. Trường hợp 5: người dùng có nhu cầu tiếp cận đặc biệt

Một yêu cầu MFA không nên mặc định ép tất cả người dùng **phải có smartphone hoặc sử dụng vân tay**.

Các phương thức có thể đáp ứng cùng chính sách mà không cần hạ bảo đảm:

- Khóa bảo mật FIDO2 có **PIN**, không đòi cảm biến vân tay.
- Passkey được kích hoạt bằng PIN hoặc phương thức cục bộ được hỗ trợ.
- Thiết bị xác thực phần cứng được tổ chức cung cấp.
- Quy trình sử dụng phù hợp cho người khó thao tác trên màn hình nhỏ hoặc không có kết nối di động.

**Ưu tiên thiết kế phương thức tương đương và bao trùm**, thay vì yêu cầu người dùng tự xin “ngoại lệ yếu hơn”. Nếu thật sự không có phương pháp đáp ứng policy và cần ngoại lệ có thời hạn, phải chọn cách bảo vệ tối đa khả thi, có người hỗ trợ, không công khai dữ liệu nhạy cảm của người dùng và có kế hoạch loại bỏ rào cản.

**Không coi một đặc điểm cá nhân là lý do mặc định để giảm an ninh hoặc từ chối tiếp cận.** Mục tiêu là duy trì cả **an toàn và khả năng sử dụng**.

## 19. Trường hợp 6: nhà thầu/đối tác và tài khoản không phải người

### Đối tác có danh tính người dùng

Nhà thầu vẫn cần **danh tính riêng, MFA theo mức bảo đảm đã thống nhất và quyền tối thiểu**. Nếu hệ thống đối tác chưa hỗ trợ đúng chuẩn:

- Cân nhắc cấp danh tính được quản lý trong miền của tổ chức hoặc truy cập qua gateway áp MFA.
- Giới hạn hệ thống, thời gian và hành động; dùng quyền JIT khi khả thi.
- Có chủ sở hữu nội bộ bảo lãnh, phê duyệt rủi ro và chịu trách nhiệm thu hồi đúng hạn.
- Không chia sẻ một tài khoản người dùng chung để né việc cấp yếu tố riêng.

### Tài khoản dịch vụ và workload

Các danh tính **không có người tương tác** không thể dùng quy trình “nhập OTP bằng điện thoại” như người dùng. Chúng cần **chính sách xác thực máy riêng**: managed identity, chứng thư/khóa mật mã, workload identity, vòng đời secret, quyền tối thiểu và giám sát.

Không gộp “service account không có MFA người dùng” vào một danh sách ngoại lệ MFA của nhân viên rồi bỏ qua bảo vệ. Thay vào đó phải có **chính sách riêng với kiểm soát tương đương cho danh tính phi con người**; những sai khác trong chính sách đó mới được quản lý như ngoại lệ của nó.

## 20. Sự cố diện rộng: thời điểm dễ bị mở bypass quá rộng

Khi IdP, dịch vụ push hoặc hệ thống đăng ký thiết bị bị gián đoạn, áp lực khôi phục kinh doanh có thể khiến nhóm vận hành muốn **tạm bỏ MFA toàn bộ**.

Đây là quyết định rủi ro rất lớn vì nó đồng thời mở đường cho **tất cả mật khẩu bị đánh cắp** hoặc các cuộc đăng nhập đang bị ngăn trước đó.

### Phương án ứng cứu

1. Xác minh phạm vi sự cố và lựa chọn dự phòng vẫn đạt mức bảo đảm.
2. Kích hoạt **kế hoạch duy trì hoạt động** đã duyệt, tránh tạo luồng bypass mới trong lúc hỗn loạn.
3. Ưu tiên phục hồi những dịch vụ cốt lõi qua tài khoản/thiết bị khẩn cấp được bảo vệ.
4. Nếu buộc phải cấp truy cập giảm bảo đảm và chính sách cho phép, **giới hạn nhỏ nhất có thể**, rõ thời điểm kết thúc, phân quyền tối thiểu và giám sát liên tục.
5. Ghi quyết định của incident commander và chủ sở hữu rủi ro; gắn sự kiện với hồ sơ ngoại lệ.
6. Sau khi dịch vụ hoạt động bình thường, **thu hồi ngoại lệ, đánh giá phiên đã cấp, điều tra log và làm post-incident review**.

**Không dùng “đang có sự cố” làm lý do để bỏ yêu cầu phê duyệt và truy vết**; chỉ thay cơ chế phê duyệt theo runbook khẩn cấp đã định trước, có kiểm soát hậu kiểm.

## 21. Ngoại lệ phải được giám sát như một quyền truy cập nhạy cảm

Trong thời gian ngoại lệ còn hiệu lực, cần quan sát **hành vi và trạng thái**:

- Tài khoản nào vừa được thêm vào nhóm bypass và do ai thao tác?
- Các lần đăng nhập khi ngoại lệ có hiệu lực tới từ thiết bị, mạng và thời điểm nào?
- Có đăng nhập thất bại dồn dập hoặc thay đổi IP/thiết bị bất thường không?
- Người dùng có cố gắng **thêm authenticator, đổi email khôi phục hoặc nâng quyền** không?
- Có quyền nào được dùng **ngoài scope** phê duyệt không?
- Kiểm soát bù đắp như gateway, thiết bị quản lý, session recording, alert có còn hoạt động không?
- Có tới hạn rà soát/đóng hoặc owner đã đổi vai trò/nghỉ việc không?

**Tín hiệu thiết bị và vị trí không phải bằng chứng danh tính chắc chắn**, nhưng hữu ích để phát hiện rủi ro khi kết hợp với kiểm soát phù hợp.

### Nếu bù đắp ngừng hoạt động

Một ngoại lệ được phê duyệt **có điều kiện**. Nếu access gateway hỏng, log không còn ghi, thiết bị bị mất trạng thái quản lý hoặc quyền được mở rộng ngoài duyệt:

1. Cảnh báo người chịu trách nhiệm.
2. Đánh giá **thu hồi tạm hoặc chặn truy cập** theo chính sách đã duyệt.
3. Khắc phục/kiểm thử kiểm soát trước khi cho dùng lại.
4. Ghi quyết định và lý do, không âm thầm giữ nguyên ngoại lệ.

**Phê duyệt không phải giấy phép để tiếp tục sử dụng khi các điều kiện phê duyệt đã không còn đúng.**

## 22. Gia hạn không phải thao tác hành chính tự động

Nếu ngoại lệ sắp hết hạn nhưng kế hoạch thoát chưa hoàn tất, người yêu cầu phải trình bày:

- **Vì sao cam kết trước chưa được thực hiện?** Có phụ thuộc kỹ thuật, thiết bị hay thiếu nguồn lực?
- **Thời gian và mức sử dụng thực tế** của ngoại lệ.
- Kiểm soát bù đắp đã hoạt động và được kiểm thử ra sao?
- Có sự cố, cảnh báo hoặc thay đổi threat landscape nào không?
- Có thể **thu hẹp phạm vi** hoặc bỏ một phần quyền không?
- Ngày kết thúc mới có căn cứ gì? Ai sẽ chịu trách nhiệm?
- Rủi ro còn lại có còn nằm trong ngưỡng được phê duyệt không?

**Mỗi lần gia hạn phải có quyết định mới** và giữ lịch sử phê duyệt cũ. Nhiều lần gia hạn cùng nguyên nhân là tín hiệu **nợ bảo mật hoặc thất bại trong quản trị**, nên được đưa lên cấp quyết định phù hợp thay vì đổi ngày hết hạn âm thầm.

Khi owner không còn phù hợp, cần chuyển giao trách nhiệm **có ghi nhận**; không giữ ngoại lệ “vô chủ” chỉ vì tài khoản vẫn hoạt động.

## 23. Kiểm thử kiểm soát trước, trong và sau ngoại lệ

| Thời điểm | Phép kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| **Trước khi bật** | Tài khoản ngoài scope thử truy cập bằng phương thức yếu | **Bị từ chối** |
| **Trước khi bật** | Tài khoản trong scope truy cập tài nguyên ngoài duyệt | **Bị từ chối** |
| **Sau khi bật** | Tài khoản được duyệt dùng đúng đường truy cập | Chỉ truy cập quyền tối thiểu đã định |
| **Sau khi bật** | Thử đi thẳng vào ứng dụng bỏ qua gateway | **Bị chặn** |
| **Trong thời hạn** | Phát sinh hoạt động bất thường | Có cảnh báo/đầu mối xử lý |
| **Trong thời hạn** | Kiểm soát bù đắp trọng yếu bị tắt | Có cảnh báo và xử lý theo chính sách |
| **Trước khi hết hạn** | Nhắc owner và kiểm tra exit criterion | Có lịch chuyển đổi rõ |
| **Sau khi hết hạn** | Dùng lại quyền/phương thức tạm | **Bị từ chối** |
| **Sau khi hết hạn** | Thử phiên/token cấp trong thời kỳ ngoại lệ | Được xử lý theo chính sách thu hồi/reauth |
| **Khi thu hồi sớm** | Owner hoặc vai trò thay đổi, phát hiện sự cố | Ngoại lệ không còn hiệu lực, có audit |

**Kiểm thử trên tài khoản/thiết bị được ủy quyền** và tránh tác động production ngoài lịch được phê duyệt. Không kiểm tra bằng cách cố truy cập tài khoản của người khác hoặc bỏ bảo vệ thật trong giờ vận hành.

## 24. Đóng ngoại lệ là một thay đổi kỹ thuật có bằng chứng

Một hồ sơ chỉ nên chuyển sang **CLOSED** sau khi đã có bằng chứng:

1. **Lý do ban đầu không còn**: đã cấp khóa, chuyển SSO, sửa ứng dụng, khôi phục IdP hoặc hoàn thành hành động đã cam kết.
2. **Nhóm/policy tạm đã được gỡ** và không còn đường bypass.
3. **Tài khoản xác thực lại thành công** bằng phương thức chuẩn, khi cần.
4. **Session/token liên quan** được xử lý theo chính sách.
5. **Kiểm soát tạm** được dọn bỏ nếu không cần, tránh giữ đường truy cập phụ.
6. **Audit trail** đầy đủ: ngày hết hạn/thu hồi, người thực hiện, bằng chứng và lý do đóng.
7. Chủ sở hữu hệ thống và người theo dõi rủi ro đã được thông báo.

**Hết hạn trên giấy không đồng nghĩa ngoại lệ đã bị thu hồi kỹ thuật.** Ngược lại, việc thu hồi thành công nhưng ticket vẫn mở có thể khiến người kiểm toán nhầm rằng quyền vẫn tồn tại. Cần khớp **trạng thái hồ sơ với trạng thái thật của hệ thống**.

## 25. Đo lường để phát hiện ngoại lệ trở thành “bình thường mới”

Các chỉ số hữu ích:

| Chỉ số | Điều cần nhận ra |
| --- | --- |
| **Số ngoại lệ đang hoạt động** | Có bao nhiêu đường hạ chính sách còn mở? |
| **Tỷ lệ đã quá hạn nhưng vẫn có hiệu lực** | Có thất bại trong tự thu hồi không? |
| **Tuổi ngoại lệ và số lần gia hạn** | Có tồn đọng lâu dài không? |
| **Tỷ lệ thiếu owner/approval** | Có quyết định rủi ro không rõ trách nhiệm không? |
| **Phân bố theo phương thức và hệ thống** | Những ứng dụng nào tạo nhiều ngoại lệ nhất? |
| **Tỷ lệ có exit plan và tiến độ đúng mốc** | Kế hoạch giảm ngoại lệ có thực chất không? |
| **Số lần bù đắp thất bại/bị tắt** | Kiểm soát đã duyệt có ổn định không? |
| **Sự cố và cảnh báo trong thời kỳ ngoại lệ** | Rủi ro còn lại có cao hơn dự kiến không? |
| **Tỷ lệ chuyển sang phương thức chuẩn** | Đã giải quyết gốc rễ hay chỉ gia hạn? |

Các chỉ số cần có **mẫu số và thời gian đo rõ**, ví dụ số ngoại lệ đang hoạt động chia theo số tài khoản thuộc chính sách, thay vì chỉ nói tổng số ngày càng tăng. Không dùng dữ liệu để quy trách nhiệm thiếu công bằng cho người có nhu cầu tiếp cận đặc biệt; ưu tiên sửa rào cản kỹ thuật và khả năng cung cấp phương thức đạt chuẩn.

## 26. Bài tập tình huống

### Bài A – Xin miễn FIDO2 trong 90 ngày

Một nhóm quản trị đề nghị dùng **mật khẩu + TOTP** trong 90 ngày vì chưa nhận đủ khóa FIDO2. Chính sách bắt buộc phương thức chống phishing.

**Câu hỏi:** Có nên đánh dấu “đạt chính sách MFA chống phishing” không?

**Đáp án:** **Không.** TOTP có thể tạo MFA nhưng không chống phishing ở mức tương đương FIDO2. Nếu được phép chấp nhận rủi ro, cần owner, phạm vi, thời hạn ngắn phù hợp, bù đắp, lịch cấp khóa và phê duyệt đúng thẩm quyền. Quyền quản trị rất nhạy cảm có thể cần từ chối ngoại lệ hoặc phân công người đã có khóa.

### Bài B – Mất điện thoại

Một người mất điện thoại nhưng có khóa bảo mật thứ hai đã đăng ký, đủ mức bảo đảm.

**Câu hỏi:** Có cần tạo ngoại lệ không?

**Đáp án:** Thông thường **không**. Dùng phương thức dự phòng hợp lệ, thu hồi thiết bị mất và rà soát session. Không cần hạ chính sách chỉ vì thiết bị chính không có sẵn.

### Bài C – Legacy app sau access gateway

Ứng dụng đã được đặt sau cổng MFA nhưng vẫn cho đăng nhập trực tiếp bằng URL nội bộ với mật khẩu đơn.

**Câu hỏi:** Cổng MFA đã giải quyết rủi ro chưa?

**Đáp án:** **Chưa.** Đường bypass trực tiếp còn tồn tại. Phải đóng đường này, phân đoạn mạng hoặc thay kiến trúc và kiểm thử trước khi kết luận cổng đã thực thi MFA cho toàn bộ luồng truy cập.

### Bài D – Ngoại lệ hết hạn

Ticket đã có trạng thái **EXPIRED**, nhưng tài khoản vẫn nằm trong nhóm không yêu cầu MFA.

**Câu hỏi:** Đã hoàn tất chưa?

**Đáp án:** **Chưa.** Trạng thái hồ sơ không thay thế kiểm soát kỹ thuật. Cần gỡ nhóm/policy, kiểm tra truy cập và phiên, ghi bằng chứng, sau đó mới đóng ngoại lệ.

### Bài E – Tài khoản khẩn cấp

Một tổ chức có tài khoản recovery không phụ thuộc IdP chính nhưng chỉ một nhân viên biết mật khẩu và không có log khi sử dụng.

**Câu hỏi:** Điểm rủi ro chính là gì?

**Đáp án:** Một điểm thất bại duy nhất, nguy cơ lạm dụng và không thể kiểm toán. Cần xem cơ chế bảo quản credential, phân tách trách nhiệm, cảnh báo ngay, nhật ký và diễn tập trong quy trình break-glass.

### Bài F – Người dùng không sử dụng được cảm biến vân tay

Một nhân viên không thể dùng vân tay; khóa FIDO2 có PIN đáp ứng mức bảo đảm của tổ chức.

**Câu hỏi:** Có cần ghi ngoại lệ MFA không?

**Đáp án:** **Không**, nếu PIN + khóa đáp ứng chính sách. Đây là **phương thức tiếp cận tương đương**, nên được hỗ trợ chính thức thay vì xem người dùng là trường hợp miễn trừ.

## 27. Checklist trước khi phê duyệt và đóng ngoại lệ

### Trước khi phê duyệt

- [ ] Đã ghi rõ **điều khoản chính sách MFA bị sai khác**.
- [ ] Đã kiểm tra phương thức thay thế hợp lệ và khả năng tiếp cận trước khi xin hạ chuẩn.
- [ ] Có **lý do, bằng chứng, phạm vi tài khoản/tài nguyên/quyền** tối thiểu.
- [ ] Có **chủ sở hữu rủi ro** và người phê duyệt đúng thẩm quyền.
- [ ] Đã đánh giá tài nguyên nhạy cảm, yêu cầu pháp lý và **ngưỡng rủi ro không được vượt**.
- [ ] Có kiểm soát bù đắp **theo mối đe dọa**, mô tả cách hoạt động, owner và bằng chứng kiểm thử.
- [ ] Có thời điểm **bắt đầu, kết thúc**, nhắc rà soát và điều kiện thu hồi sớm.
- [ ] Có **exit plan**, người thực hiện và milestone khả thi.
- [ ] Đã thử rằng ngoài scope vẫn bị enforce MFA và không có đường bypass khác.

### Trong khi còn hiệu lực

- [ ] Ngoại lệ chỉ áp dụng đúng phạm vi, không tắt MFA diện rộng.
- [ ] Các kiểm soát bù đắp còn hoạt động; có alert khi thất bại.
- [ ] Đăng nhập, thay quyền, đổi yếu tố và hoạt động bất thường được giám sát phù hợp.
- [ ] Owner còn hiệu lực, chịu trách nhiệm và tiến độ thoát ngoại lệ được cập nhật.
- [ ] Gia hạn, nếu cần, trải qua **đánh giá rủi ro và phê duyệt mới**, không tự động lặp vô hạn.

### Khi đóng hoặc thu hồi

- [ ] Hết hạn/thu hồi đã **có tác dụng kỹ thuật**, không chỉ đổi trạng thái ticket.
- [ ] Đã xác minh đăng nhập chuẩn hoặc áp dụng hạn chế truy cập cần thiết.
- [ ] Session/token và quyền tạm được xử lý theo chính sách.
- [ ] Có log, bằng chứng test và người xác nhận hoàn thành.
- [ ] Đã báo các bên liên quan và không còn ngoại lệ vô chủ.

## Ghi nhớ

- **Ngoại lệ chính sách MFA không phải quyền truy cập vĩnh viễn**: phải có owner, phạm vi, thời hạn, bù đắp và điều kiện kết thúc.
- **Ưu tiên phương thức thay thế vẫn đạt chuẩn** trước khi chấp nhận một luồng yếu hơn.
- **Chấp nhận rủi ro không phải chứng nhận tuân thủ**; không đánh dấu đạt MFA hoặc AAL nếu thiếu những yếu tố bắt buộc.
- **Kiểm soát bù đắp phải giảm rủi ro cụ thể và có bằng chứng thực thi**, không chỉ là khẩu hiệu.
- **Quyền tối thiểu, thời gian tối thiểu, khả năng phát hiện và thu hồi kỹ thuật** quan trọng hơn một email “đã đồng ý”.
- **Gia hạn là quyết định mới**; ngoại lệ kéo dài nhiều lần là dấu hiệu cần giải quyết nguyên nhân gốc.
- **Break-glass, accessibility và recovery** phải có quy trình riêng được bảo vệ, không biến thành lý do bỏ MFA vô hạn.
- **Đóng ngoại lệ phải kiểm chứng truy cập thật**: chính sách cũ được áp lại, đường bypass bị chặn, phiên liên quan được xử lý.

### Tài liệu tham khảo

- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): yêu cầu authenticator, mức bảo đảm, xác thực lại, vòng đời và **restricted authenticators**.
- [NIST SP 800-63B-4 – Restricted Authenticators](https://pages.nist.gov/800-63-4/sp800-63b.html#restricted-authenticators): điều kiện đánh giá/chấp nhận rủi ro với PSTN, phương thức không bị hạn chế và kế hoạch di chuyển.
- [CISA – Implementing Phishing-Resistant MFA](https://www.cisa.gov/resources-tools/resources/implementing-phishing-resistant-mfa): lộ trình tăng mức bảo vệ, trường hợp legacy và kiểm soát trong giai đoạn chuyển đổi.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA, hạ cấp phương thức, thay yếu tố, recovery và giám sát.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực lại, chính sách truy cập và rủi ro đăng nhập.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): quản lý session/token khi thay đổi bảo đảm.
- [NIST SP 800-53 Rev. 5 – Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): tham chiếu nhóm kiểm soát về nhận dạng/xác thực, quản lý tài khoản, kiểm toán và đánh giá rủi ro.

**Lưu ý:** Các bảng về cấp quyền, ví dụ thời hạn và vai trò trong bài là **mẫu thực hành**, không thay thế quy định của từng tổ chức. Nếu tiêu chuẩn, hợp đồng hoặc pháp luật không cho phép một hình thức hạ bảo đảm, người phê duyệt nội bộ không thể biến nó thành hợp lệ bằng cách đặt tên “ngoại lệ có bù đắp”.
