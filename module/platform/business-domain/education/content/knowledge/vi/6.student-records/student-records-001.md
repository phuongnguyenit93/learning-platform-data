# Thông tin cá nhân và lịch sử điều chỉnh định danh

> **Trọng tâm bài học:** Phân tích thông tin cá nhân của người học và lịch sử điều chỉnh sao cho danh sách thi, kết quả học tập và tài liệu đã phát hành vẫn truy về đúng chủ thể. **Nguyên tắc cốt lõi:** Dùng mã người ổn định, tách hiệu lực nghiệp vụ khỏi thời điểm ghi nhận và chỉ áp dụng thay đổi theo bằng chứng, thẩm quyền, phiên bản chính sách của cơ sở đào tạo.

## Mục tiêu học tập

- Phân biệt người học, hồ sơ theo học, mã sinh viên, tài khoản và giấy tờ định danh trong cùng cơ sở đào tạo.
- Phân loại cập nhật liên hệ, sửa sai, thay đổi định danh thực tế và nghi trùng để chọn đúng quy trình xử lý.
- Thiết kế dấu vết trước/sau và hai trục thời gian để tái hiện dữ liệu hiện tại cũng như thông tin đã dùng khi phát hành tài liệu.
- Kiểm chứng tác động của một điều chỉnh tới lần đăng ký, lần thi, danh sách chờ và công nhận tín chỉ theo chương trình của khóa.
- Xây dựng quy tắc nghiệm thu cho phê duyệt, xung đột phiên bản, đối soát liên hệ thống và quyền truy cập lịch sử định danh.

## 1. Vì sao hồ sơ định danh cần được quản lý xuyên suốt quá trình đào tạo?

Một người có thể nộp nhiều hồ sơ tuyển sinh, nhập học vào hai chương trình, bảo lưu rồi quay lại học, đổi giấy tờ định danh và cuối cùng trở thành cựu người học. Nhà trường cần biết các hoạt động đó thuộc về ai, nhưng không thể dùng một giá trị dễ thay đổi như họ tên, email hoặc số giấy tờ để nối toàn bộ lịch sử.

Đối với nghiệp vụ giáo dục, điều chỉnh thông tin cá nhân còn ảnh hưởng đến danh sách lớp, nhận diện người dự thi, bảng điểm, học phí, quyết định công nhận tín chỉ và văn bằng. Sửa sai một ký tự trong tên không được làm mất kết quả học tập; ngược lại, gộp nhầm hai người có thể làm lộ thông tin và ghi nhận thành tích sai chủ thể.

Bài học tập trung vào ba câu hỏi:

1. Nhà trường đang quản lý một **con người**, một **hồ sơ trong chương trình đào tạo** hay một **tài khoản truy cập**?
2. Thông tin nào đang có hiệu lực, được xác minh bằng gì và theo chính sách nào?
3. Khi thông tin thay đổi, phải bảo toàn lịch sử và xử lý các hồ sơ đào tạo liên quan ra sao?

Các quy định, mã và mốc thời gian trong ví dụ dưới đây là **dữ liệu giả định để học phân tích nghiệp vụ**, không phải quy chế áp dụng chung cho mọi cơ sở đào tạo. Khi triển khai thực tế, phải xác nhận quy chế của cơ sở, phạm vi chương trình, phiên bản chính sách và căn cứ pháp lý áp dụng.

## 2. Phân biệt các đối tượng trước khi xác định trường dữ liệu

### 2.1. Một người không đồng nhất với một mã sinh viên

| Đối tượng | Ý nghĩa nghiệp vụ | Điều cần giữ ổn định |
|---|---|---|
| Người học ở cấp cơ sở đào tạo | Chủ thể được nhận diện xuyên các lần tuyển sinh và quá trình học trong phạm vi nhà trường | Mã nội bộ của người, không đổi chỉ vì sửa tên hoặc đổi giấy tờ |
| Hồ sơ dự tuyển | Một lần nộp hồ sơ vào đợt, ngành hoặc chương trình cụ thể | Mã hồ sơ dự tuyển, kết quả và minh chứng của lần dự tuyển đó |
| Hồ sơ theo học chương trình | Quan hệ giữa người học với chương trình, khóa và hình thức đào tạo | Mã hồ sơ theo học, khóa tuyển và phiên bản chương trình áp dụng |
| Mã sinh viên | Mã nghiệp vụ nhà trường cấp theo quy tắc của mình | Lịch sử cấp, ngừng dùng hoặc thay mã nếu quy chế cho phép |
| Tài khoản truy cập | Phương tiện đăng nhập và thực hiện giao dịch | Liên kết tới đúng chủ thể và quyền truy cập còn hiệu lực |
| Giấy tờ định danh | Bằng chứng giúp xác minh một hoặc nhiều thuộc tính của người | Loại giấy tờ, cơ quan cấp, thời hạn và quan hệ giữa giấy tờ cũ với mới |

Một người có thể có nhiều hồ sơ dự tuyển. Việc được nhận vào chương trình thứ hai không mặc nhiên tạo một con người mới; quy tắc cấp thêm mã sinh viên hay dùng chung mã phải được xác nhận tại từng cơ sở.

Mã nội bộ của người trong bài này chỉ có ý nghĩa **trong phạm vi cơ sở đào tạo**. Không giả định rằng mã đó có thể nhận diện người học ở tất cả các trường hoặc thay thế định danh của hệ thống quốc gia.

### 2.2. Những đối tượng học vụ không được nhập làm một

- **Học phần**: đơn vị kiến thức trong danh mục và chương trình, chẳng hạn Cơ sở dữ liệu.
- **Lớp học phần**: lần tổ chức giảng dạy học phần cho một nhóm người học cụ thể.
- **Kỳ học**: khoảng thời gian học vụ mà nhà trường sử dụng để tổ chức hoạt động đào tạo.
- **Lần đăng ký học phần**: giao dịch của một hồ sơ theo học vào một lớp học phần. Học lại có thể tạo lần đăng ký khác.
- **Lần thi**: một lần người học được ghi nhận tham dự hoặc có kết quả đánh giá theo quy chế; không đồng nhất với lần đăng ký.
- **Khóa và chương trình áp dụng**: căn cứ xác định cấu trúc đào tạo, điều kiện tiên quyết và yêu cầu hoàn thành đối với hồ sơ theo học.

Tất cả các đối tượng này phải truy về đúng hồ sơ theo học và người học. Đổi họ tên không tạo lần đăng ký mới, không tạo lần thi mới và không tự chuyển người học sang chương trình của khóa khác.

## 3. Nhóm thông tin và cách xác định nguồn có thẩm quyền

Không nên thiết kế một biểu mẫu duy nhất rồi coi mọi ô nhập là thông tin đã xác minh.

| Nhóm | Ví dụ thuộc tính | Điểm cần làm rõ |
|---|---|---|
| Định danh chính thức | Họ tên dùng trên hồ sơ, ngày sinh, thông tin giấy tờ | Bằng chứng được chấp nhận, người xác minh và thời điểm có hiệu lực |
| Tên sử dụng trong giao tiếp | Tên hiển thị, cách xưng hô nếu cơ sở có hỗ trợ | Được dùng ở màn hình nào; không tự thay tên trên văn bằng |
| Liên hệ | Email, số điện thoại, địa chỉ nhận thư | Đã kiểm tra khả năng liên hệ chưa; có đồng thời là kênh khôi phục tài khoản không |
| Liên hệ khẩn cấp | Người liên hệ, mối quan hệ, số liên hệ | Mục đích sử dụng và phạm vi người được xem |
| Giấy tờ và bằng chứng | Tham chiếu hồ sơ kiểm chứng, loại tài liệu, ngày tiếp nhận | Ai được xem bản đầy đủ, bản nào đã hết giá trị hoặc bị thay thế |
| Liên kết học vụ | Hồ sơ theo học, mã sinh viên, khóa, chương trình áp dụng | Nguồn quản lý là nghiệp vụ đào tạo, không phải người học tự sửa |
| Dấu vết thay đổi | Yêu cầu, giá trị trước/sau, lý do, người quyết định | Khả năng giải thích vì sao một thông tin được dùng tại một thời điểm |

Với mỗi thuộc tính cần xác định rõ:

- Người khai báo và nguồn kiểm chứng có thể khác nhau.
- Giá trị mới khai báo chưa chắc đã thay thế giá trị chính thức.
- Việc xác thực email chỉ chứng minh khả năng kiểm soát địa chỉ tại thời điểm kiểm tra, không đủ để chứng minh hai hồ sơ thuộc cùng người.
- Số giấy tờ có thể thay đổi; thiếu số giấy tờ không tự động đồng nghĩa với người mới.
- Mã sinh viên do nhà trường cấp không phải bằng chứng duy nhất xác nhận danh tính của người đang yêu cầu thay đổi.

Trong trao đổi với cơ sở đào tạo, cần hỏi cả **nguồn có thẩm quyền theo từng trường dữ liệu**. Ví dụ, phòng tuyển sinh tiếp nhận dữ liệu ban đầu, bộ phận hồ sơ xác minh thông tin chính thức, còn người học được tự cập nhật một số thông tin liên hệ. Không mặc định phòng ban nào cũng được sửa mọi thuộc tính.

## 4. Phân loại thay đổi để không dùng sai quy trình

| Loại tình huống | Ví dụ | Hệ quả cần phân tích |
|---|---|---|
| Sửa lỗi nhập liệu | Tên trên hồ sơ bị thiếu dấu so với bằng chứng đã được chấp nhận | Sửa giá trị sai, ghi nhận nguyên nhân và rà soát tài liệu đã phát hành |
| Thay đổi thông tin thực tế | Người học cung cấp bằng chứng đổi tên hoặc giấy tờ mới | Xác định ngày thay đổi có hiệu lực và quan hệ với thông tin trước |
| Cập nhật liên hệ | Đổi địa chỉ nhận thư | Có thể cho tự cập nhật theo chính sách; không nhất thiết chờ luồng duyệt định danh |
| Điều chỉnh mã nghiệp vụ | Nhà trường cấp lại mã sinh viên theo quyết định | Giữ liên kết giữa mã cũ và mới, không cấp lại toàn bộ kết quả học tập |
| Nghi trùng người | Hai hồ sơ có nhiều thuộc tính giống nhau | Chuyển xác minh trùng, không tự gộp chỉ vì điểm tương đồng cao |
| Gộp hồ sơ trùng đã xác minh | Cùng người được tạo hai mã nội bộ | Phê duyệt riêng và đối chiếu quan hệ học vụ, học phí, tài khoản |
| Tách hồ sơ đã gộp nhầm | Kết quả của hai người bị nối vào một hồ sơ | Xác định đúng chủ thể từng giao dịch, bảo toàn dấu vết và sửa tác động liên quan |

Sửa lỗi và thay đổi thực tế có thể cùng cho ra một tên hiện tại, nhưng cách giải thích lịch sử khác nhau. Khi sửa lỗi, nhà trường kết luận dữ liệu từng ghi nhận là sai. Khi đổi tên có hiệu lực từ một ngày nhất định, tên cũ có thể đã đúng trong giai đoạn trước.

Chuyển ngành, đổi chương trình, bảo lưu hoặc thôi học là thay đổi quan hệ học vụ. Chúng có thể ảnh hưởng thông tin hiển thị trên hồ sơ, nhưng không được xử lý như chỉnh sửa định danh cá nhân.

## 5. Chính sách điều chỉnh phải có phạm vi và phiên bản

Một quy tắc như “đổi tên phải được duyệt” chưa đủ để xác định cách vận hành. Cần làm rõ cơ sở đào tạo, đơn vị tiếp nhận, đối tượng áp dụng, ngày hiệu lực, bằng chứng cần có và cách xử lý hồ sơ đang chờ khi quy chế đổi.

Ví dụ cơ sở giả định **Đại học Minh Hòa**, mã cơ sở **MH**:

| Thuộc tính chính sách | Giá trị giả định |
|---|---|
| Mã và phiên bản | HS-NH/2026.1 |
| Hiệu lực | Từ 01/08/2026 |
| Phạm vi | Hồ sơ người học hệ đại học do MH quản lý |
| Liên hệ thông thường | Người học được tự cập nhật sau khi kiểm tra kênh liên hệ theo quy định |
| Họ tên, ngày sinh, giấy tờ định danh | Phải có yêu cầu, bằng chứng và xác minh |
| Phê duyệt điều chỉnh định danh | Người duyệt thuộc bộ phận hồ sơ; không tự duyệt yêu cầu do chính mình lập |
| Tài liệu đã phát hành | Không sửa âm thầm bản đã phát hành; phân loại để quyết định đính chính hoặc cấp lại |
| Hồ sơ đang chờ khi có phiên bản mới | Tiếp tục dùng phiên bản đã tiếp nhận, trừ khi có quyết định chuyển tiếp được ghi rõ |

Đây là lựa chọn của tình huống học tập, không phải yêu cầu pháp lý chung. Một cơ sở khác có thể tổ chức thẩm quyền hoặc quy tắc chuyển tiếp khác.

Mỗi yêu cầu cần lưu được phiên bản chính sách đã dùng để xét. Không chỉ trỏ tới “quy chế mới nhất”, vì sau này quy chế mới có thể yêu cầu bằng chứng khác.

Cần phân biệt ít nhất ba loại phiên bản:

1. **Phiên bản chính sách hồ sơ**: quyết định cách xác minh và duyệt thay đổi định danh.
2. **Phiên bản chương trình áp dụng cho khóa**: quyết định yêu cầu học tập của hồ sơ theo học.
3. **Phiên bản quy chế học vụ liên quan**: quyết định đăng ký, thi, phúc khảo, công nhận tín chỉ hoặc xét tốt nghiệp.

Đổi chính sách hồ sơ không tự làm thay đổi chương trình đào tạo của người học. Khi điều chỉnh định danh dẫn đến xem xét lại một kết quả học vụ, quyết định học vụ vẫn phải dựa trên đúng chương trình và quy chế áp dụng.

## 6. Quy trình từ yêu cầu đến cập nhật có hiệu lực

### 6.1. Luồng chính

1. **Tiếp nhận**: xác định người yêu cầu, người bị ảnh hưởng, thuộc tính cần đổi, giá trị đề nghị và lý do.
2. **Phân loại**: cập nhật liên hệ, sửa sai định danh, đổi định danh hoặc nghi trùng hồ sơ.
3. **Xác định phạm vi chính sách**: chọn cơ sở, phiên bản và quy tắc chuyển tiếp phù hợp.
4. **Kiểm tra bằng chứng**: đối chiếu thuộc tính, tình trạng giấy tờ và thẩm quyền của người yêu cầu.
5. **Đánh giá tác động**: danh sách thi đang chốt, bảng điểm đã phát hành, hồ sơ công nhận tín chỉ, chứng từ học phí và hồ sơ tốt nghiệp.
6. **Ra quyết định**: chấp thuận, từ chối hoặc yêu cầu bổ sung; ghi căn cứ và người quyết định.
7. **Áp dụng**: tạo phiên bản định danh có hiệu lực, giữ liên kết cũ và không tạo lại các giao dịch học vụ.
8. **Xử lý hệ thống, tài liệu liên quan**: cập nhật nơi được phép, lập yêu cầu đính chính/cấp lại nơi cần quyết định riêng.
9. **Thông báo và kết thúc**: thông báo đúng người, không gửi dữ liệu nhạy cảm không cần thiết; chỉ hoàn tất khi các việc bắt buộc đã được đối soát.

Việc được phê duyệt và việc đã áp dụng thành công là hai mốc khác nhau. Nếu hệ thống đào tạo đã đổi tên nhưng hệ thống tổ chức thi chưa nhận được thay đổi, yêu cầu không nên được báo là “đã đồng bộ toàn bộ”.

### 6.2. Trạng thái của yêu cầu

Một mô hình phù hợp cho chính sách MH là:

```mermaid
flowchart TD
    A["Nháp"] --> B["Đã nộp"]
    B --> C["Đang xác minh"]
    C --> D["Chờ bổ sung"]
    D --> C
    C --> E["Chờ phê duyệt"]
    E --> F["Từ chối"]
    E --> G["Đã duyệt"]
    G --> H["Chờ áp dụng"]
    H --> I["Đã áp dụng tại hồ sơ"]
    I --> J["Đang đối soát tác động"]
    J --> K["Hoàn tất các việc bắt buộc"]
    A --> L["Đã hủy theo chính sách"]
    B --> L
    D --> L
```

Các nút từ Nháp đến Đã áp dụng mô tả yêu cầu điều chỉnh; hai nút đối soát và hoàn tất mô tả công việc xử lý tác động. Không coi việc áp dụng ở hồ sơ là bằng chứng mọi hệ thống và tài liệu đã được xử lý xong. Nhánh hủy chỉ được dùng khi đáp ứng điều kiện hủy của chính sách MH.

Nếu yêu cầu bổ sung làm thay đổi giá trị đề nghị hoặc bằng chứng cốt lõi, phải xác định có cần xác minh lại hay không. Nếu yêu cầu đã được duyệt nhưng chưa áp dụng và bị phát hiện sai, không dùng đường hủy dành cho bản nháp để xóa dấu vết; cần quyết định thu hồi hoặc thay thế có căn cứ.

Không dùng một trường trạng thái cho tất cả đối tượng. **Yêu cầu** có thể đã áp dụng; **giấy tờ** có thể đã hết hạn; **phiên bản định danh** có thể đã bị thay thế; **hồ sơ theo học** có thể đang bảo lưu. Các trạng thái này mô tả những việc khác nhau.

## 7. Lịch sử định danh: điều gì đúng và nhà trường biết từ khi nào?

### 7.1. Hai trục thời gian

Một lịch sử chỉ ghi “sửa lúc 10 giờ” chưa giải thích được việc có hiệu lực hồi tố.

- **Thời điểm hiệu lực nghiệp vụ**: từ khi nào giá trị được coi là có hiệu lực đối với nghiệp vụ được xác định.
- **Thời điểm ghi nhận**: khi nào nhà trường tiếp nhận hoặc áp dụng thông tin đó vào hệ thống.

Ví dụ MH tiếp nhận bằng chứng ngày 12/09/2026 cho thấy người học đã đổi tên có hiệu lực từ 01/09/2026; yêu cầu được áp dụng ngày 15/09/2026. Hồ sơ phải thể hiện cả ngày hiệu lực 01/09 và việc nhà trường chỉ áp dụng vào 15/09. Không lùi thời điểm ghi nhận về 01/09 để tạo cảm giác hệ thống đã biết sớm hơn thực tế.

Hai câu hỏi báo cáo khác nhau:

- “Theo thông tin hiện được xác minh, người này mang tên gì vào ngày 05/09?”
- “Khi lập danh sách ngày 05/09, nhà trường đã biết và sử dụng tên nào?”

Một mô hình cần trả lời được cả hai khi phạm vi nghiệp vụ yêu cầu truy nguyên.

### 7.2. Nội dung tối thiểu của một lần thay đổi

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Mã yêu cầu và mã thay đổi | Thay đổi này xuất phát từ giao dịch nào? |
| Người và hồ sơ bị ảnh hưởng | Đang sửa dữ liệu của ai; có những hồ sơ theo học nào liên quan? |
| Thuộc tính, giá trị trước/sau | Đã đổi trường nào, không chỉ ghi “cập nhật hồ sơ”? |
| Loại thay đổi và lý do | Sửa sai hay thay đổi thực tế? |
| Hiệu lực từ/đến nếu áp dụng | Giá trị đúng cho giai đoạn nghiệp vụ nào? |
| Các mốc ghi nhận, phê duyệt, áp dụng | Nhà trường xử lý vào thời điểm nào? |
| Bằng chứng và kết luận xác minh | Dựa trên tài liệu nào và đã kiểm tra điều gì? |
| Người thực hiện, người phê duyệt | Ai chịu trách nhiệm ở mỗi bước? |
| Cơ sở và phiên bản chính sách | Quy tắc nào cho phép quyết định này? |
| Kết quả xử lý liên quan | Hệ thống nào đã nhận; tài liệu nào còn chờ quyết định? |
| Tham chiếu thay thế/thu hồi | Nếu sửa lại thì nối với thay đổi cũ bằng quan hệ nào? |

Giá trị trước/sau có thể là thông tin nhạy cảm. Nhật ký nghiệp vụ phải có phân quyền và cách che phù hợp; báo cáo tác nghiệp không cần chứa toàn bộ bản chụp giấy tờ.

Nếu phải sửa một điều chỉnh sai, tạo thay đổi bù hoặc phiên bản thay thế có phê duyệt. Không xóa yêu cầu đã áp dụng, không viết lại toàn bộ lịch sử như chưa từng có sai sót. Việc lưu giữ, hạn chế truy cập hoặc xử lý dữ liệu quá thời hạn phải tuân theo chính sách của cơ sở và pháp luật áp dụng; “cần truy vết” không đồng nghĩa được giữ mọi dữ liệu cá nhân vô thời hạn.

### 7.3. Dữ liệu hiện tại và bản chụp khi phát hành

Thông tin trên màn hình hồ sơ thường cần phản ánh giá trị hiện tại đã được phê duyệt. Một bảng điểm đã ký hoặc một danh sách thi đã chốt lại là bằng chứng của giao dịch tại thời điểm phát hành.

Do đó cần phân biệt:

- **Liên kết chủ thể ổn định**: tài liệu thuộc về người nào.
- **Dữ liệu hiện tại**: phục vụ tra cứu và giao dịch mới.
- **Bản chụp khi phát hành**: tên, mã và dữ liệu đã sử dụng trên bản phát hành cụ thể.
- **Quyết định đính chính hoặc cấp lại**: nối bản cũ với bản điều chỉnh và trạng thái sử dụng của từng bản.

Thay đổi tên hiện tại không đủ để kết luận bản đã phát hành phải bị hủy, cũng không cho phép sửa âm thầm tệp đã ký. Cần có quyết định theo quy chế tương ứng.

## 8. Sản phẩm mẫu: điều chỉnh định danh tại Đại học Minh Hòa

### 8.1. Dữ kiện

Tất cả mã dưới đây là mã giả lập, không phải số giấy tờ thật.

| Dữ kiện | Giá trị |
|---|---|
| Mã người trong MH | NH-0001845 |
| Hồ sơ theo học | HTH-2026-0241 |
| Mã sinh viên | SV2026-0241 |
| Khóa, chương trình áp dụng | Khóa 2026; CNTT-2026.1 |
| Kỳ học đang xét | HK1-2026 |
| Tên đã xác minh ban đầu | Nguyễn Minh An |
| Tên mới theo bằng chứng được chấp nhận | Nguyễn Minh Anh |
| Tham chiếu giấy tờ | GIAYTO-A được thay bằng GIAYTO-B |
| Hiệu lực của tên mới trong bằng chứng | 01/09/2026 |
| Ngày nhận yêu cầu YC-017 | 12/09/2026 |
| Ngày duyệt và áp dụng | 15/09/2026 |
| Chính sách hồ sơ áp dụng | MH, HS-NH/2026.1 |

NH-0001845 có lần đăng ký DK-081 vào lớp học phần LHP-CSDL-01 của học phần CSDL-01. Lần thi THI-081A đã có danh sách chốt ngày 05/09/2026. Một bảng xác nhận kết quả KQ-009 đã được phát hành ngày 08/09/2026 với tên Nguyễn Minh An. Hồ sơ không có chuyển khóa hoặc chuyển chương trình.

### 8.2. Kết quả xử lý định danh

Sau khi YC-017 được xác minh và áp dụng:

- NH-0001845 và HTH-2026-0241 giữ nguyên; tên hiện tại là Nguyễn Minh Anh.
- Lịch sử vẫn cho thấy nhà trường dùng Nguyễn Minh An khi chốt danh sách ngày 05/09 và phát hành KQ-009 ngày 08/09.
- GIAYTO-A được đánh dấu đã thay thế theo kết luận xác minh, liên kết với GIAYTO-B; không tạo người mới.
- DK-081 và THI-081A giữ nguyên mã và quan hệ với chủ thể. Việc xử lý tên trên danh sách thi được theo dõi riêng.
- KQ-009 giữ bản phát hành cũ; bộ phận có thẩm quyền xem xét đính chính hoặc cấp lại theo quy chế tài liệu áp dụng. YC-017 không tự quyết định việc cấp lại.
- Mọi báo cáo lấy dữ liệu hiện tại có thể hiển thị tên mới, nhưng báo cáo tái hiện trạng thái đã biết tại ngày phát hành phải dùng đúng lịch sử hoặc bản chụp tương ứng.

Điểm quan trọng là **đúng chủ thể và đúng thời điểm**, không phải thay mọi chuỗi tên cũ trong mọi tệp.

### 8.3. Những nghiệp vụ không được tự động tính lại

| Nghiệp vụ liên quan | Điều cần giữ đúng khi đổi định danh |
|---|---|
| Điều kiện tiên quyết | Kiểm tra kết quả của đúng người theo CNTT-2026.1; không mất liên kết với kết quả mang tên cũ |
| Trùng lịch đăng ký | Tập hợp các lần đăng ký còn hiệu lực của cùng người trong phạm vi quy chế, không chỉ tìm bằng tên hiện tại |
| Tranh suất cuối | Quyết định giữ suất dựa vào giao dịch đăng ký và quy tắc phân bổ; sửa tên không tạo thêm một lượt chiếm chỗ |
| Danh sách chờ | Giữ thứ tự và thời điểm gia nhập theo chính sách; đổi tên không đẩy người học về cuối hàng |
| Học lại | Giữ lần đăng ký cũ và mới tách biệt; cách dùng điểm thực hiện theo quy chế của hồ sơ theo học |
| Thi và phúc khảo | Giữ nguyên lần thi, bài thi và yêu cầu phúc khảo; kiểm soát liên kết danh tính theo quy trình thi, không tìm bằng tên đơn lẻ |
| Công nhận tín chỉ | Nối bằng chứng mang tên trước với đúng người; quyết định công nhận vẫn theo chương trình và chính sách áp dụng |
| Học phí | Giữ chủ thể của khoản phải thu và thanh toán; xử lý chứng từ đã phát hành theo quy định riêng |
| Xét tốt nghiệp | Dùng đúng chương trình của khóa và lịch sử kết quả; rà soát tên dùng để phát hành văn bằng theo thời điểm chốt và quy chế |

Bài này chỉ xác định ranh giới trách nhiệm của hồ sơ định danh. Công thức chọn điểm học lại, điều kiện phúc khảo, quy tắc xếp hàng hoặc yêu cầu tốt nghiệp phải được phân tích ở nghiệp vụ tương ứng, không suy ra chỉ từ thao tác đổi thông tin cá nhân.

### 8.4. Bộ kết quả và quy tắc nghiệm thu đầu-cuối

Sản phẩm phân tích cho YC-017 gồm bảng xử lý dưới đây và bộ tiêu chí chấp nhận. Đây là phần chi tiết hóa tình huống giả định MH: bằng chứng GIAYTO-B đã được bộ phận hồ sơ chấp nhận; thẩm quyền xét đính chính KQ-009 vẫn phải được xác định theo quy chế tài liệu của MH, không suy từ HS-NH/2026.1.

| Chặng | Đầu vào và quyết định | Đầu ra phải kiểm chứng |
|---|---|---|
| Tiếp nhận | YC-017 ngày 12/09 gắn NH-0001845, HTH-2026-0241; đề nghị đổi Nguyễn Minh An thành Nguyễn Minh Anh | Có yêu cầu, tham chiếu GIAYTO-B, giá trị trước/sau và HS-NH/2026.1; chưa thay tên chính thức |
| Xác minh | Đối chiếu chủ thể, bằng chứng đổi tên có hiệu lực 01/09 và quan hệ GIAYTO-A → GIAYTO-B | Kết luận chấp nhận bằng chứng, danh sách thuộc tính được phép đổi và phiên bản hồ sơ được đối chiếu |
| Phê duyệt | Người có thẩm quyền, khác người lập, duyệt ngày 15/09 | Quyết định lưu người duyệt, phạm vi đổi tên và chính sách; không đổi khóa 2026 hoặc CNTT-2026.1 |
| Áp dụng | Đối chiếu phiên bản đã duyệt vẫn là phiên bản hiện tại | Tên hiện tại là Nguyễn Minh Anh; hiệu lực nghiệp vụ 01/09, áp dụng 15/09; NH-0001845, HTH-2026-0241, DK-081, THI-081A không đổi |
| Xử lý tác động | Danh sách THI-081A chốt 05/09; KQ-009 phát hành 08/09 bằng tên cũ | Giữ bản chụp cũ; lập việc đối soát cho bộ phận thi và việc xem xét KQ-009 cho bộ phận có thẩm quyền; ghi người phụ trách, trạng thái và căn cứ kết quả |
| Kết thúc | Đối chiếu toàn bộ việc bắt buộc thuộc YC-017 | Chỉ kết thúc khi có xác nhận xử lý hoặc quyết định không cần điều chỉnh có căn cứ cho từng việc; nếu thi chưa cập nhật thì vẫn còn việc mở, dù tên hiện tại đã đúng |

**Tiêu chí chấp nhận nghiệp vụ:**

| Mã | Given – Điều kiện | When – Sự kiện | Then – Kết quả mong đợi |
|---|---|---|---|
| AC-01 | YC-017 mới được tiếp nhận, chưa duyệt | Người học mở hồ sơ chính thức | Vẫn thấy giá trị đã xác minh trước đó; tên đề nghị chỉ xuất hiện ở khu vực theo dõi yêu cầu có phân quyền |
| AC-02 | YC-017 được duyệt đúng thẩm quyền, phiên bản đối chiếu chưa đổi | Áp dụng ngày 15/09 | Tạo lịch sử trước/sau và mốc hiệu lực 01/09; giữ mọi mã chủ thể và giao dịch; không lùi mốc áp dụng về 01/09 |
| AC-03 | KQ-009 đã phát hành 08/09 với tên Nguyễn Minh An | YC-017 áp dụng | Bản phát hành cũ không bị ghi đè; việc đính chính/cấp lại cần quyết định riêng và liên kết bản cũ với bản mới nếu được thực hiện |
| AC-04 | Hệ thống thi từ chối nhận điều chỉnh của YC-017 | Bộ phận hồ sơ đã áp dụng thành công | Ghi tác động chưa hoàn tất, giao người xử lý, giữ THI-081A và gửi lại theo cùng tham chiếu thay đổi; không tạo thêm lần thi |
| AC-05 | Một yêu cầu khác dựa trên phiên bản trước YC-017 | Yêu cầu đó được đưa vào phê duyệt hoặc áp dụng | Dừng áp dụng trên căn cứ cũ, đối chiếu lại bằng chứng và phiên bản hiện tại; không cho ghi đè theo thứ tự đến sau |
| AC-06 | Bộ phận nhận đã xác nhận cùng một thay đổi trước đó | Thông báo được gửi lại sau sự cố | Nhận diện lần xử lý trước bằng tham chiếu thay đổi, trả kết quả đối soát tương ứng; không tạo người hoặc nhân đôi giao dịch |

Ba điểm thiết kế quyết định chất lượng của sản phẩm:

1. **Nối bằng mã, không nối bằng tên:** giữ chủ thể ổn định để kết quả cũ tiếp tục dùng được khi kiểm tra tiên quyết và tín chỉ của CNTT-2026.1; học lại vẫn là những lần đăng ký riêng.
2. **Giữ cả hai trục thời gian và bản phát hành:** truy vấn tên có hiệu lực ngày 05/09 theo bằng chứng hiện tại cho ra Nguyễn Minh Anh, còn bản chụp danh sách lập ngày 05/09 vẫn thể hiện Nguyễn Minh An. Hai kết quả không mâu thuẫn vì trả lời hai câu hỏi khác nhau.
3. **Tách quyết định hồ sơ khỏi quyết định tác động:** đổi tên không tự quyết định cấp lại KQ-009, phân lại suất học hay đổi quy tắc phúc khảo. Mỗi việc có đơn vị chịu trách nhiệm và kết quả đối soát riêng, tránh báo hoàn tất quá sớm.

Nhánh biên AC-05 bảo vệ trước ghi đè đồng thời; nhánh AC-04 bảo vệ khi chỉ cập nhật được một hệ thống. Cả hai phải giữ lịch sử quyết định thay vì xóa yêu cầu hoặc tạo hồ sơ người mới để xử lý nhanh.

## 9. Xử lý nghi trùng và gộp hồ sơ

Trùng tên, ngày sinh hoặc số điện thoại là dấu hiệu để kiểm tra, không phải kết luận tự động rằng hai hồ sơ là cùng một người. Một số điện thoại có thể do gia đình dùng chung; một hồ sơ có thể nhập sai ngày sinh; một người có thể có giấy tờ cũ và mới.

Quy trình xác minh trùng cần phân biệt:

1. **Phát hiện ứng viên trùng**: ghi tiêu chí và lý do nghi ngờ, giới hạn người được xem.
2. **Đối chiếu bằng chứng**: xác minh quan hệ giữa hồ sơ và chủ thể, không chỉ so trùng chuỗi.
3. **Lập phương án**: chọn mã người được duy trì, danh sách liên kết cần chuyển và các xung đột phải giải quyết.
4. **Phê duyệt gộp**: ghi người quyết định, căn cứ và phạm vi.
5. **Áp dụng, đối soát**: xác nhận học vụ, công nợ, tài khoản và tài liệu không bị chuyển sai.
6. **Giữ khả năng truy nguyên**: mã cũ vẫn tra được quan hệ tới hồ sơ hợp nhất và quyết định gộp; quyền truy cập phải được rà soát lại.

Trước khi gộp, cần kiểm tra riêng:

- Hai hồ sơ có phải hai chương trình hợp lệ của cùng người không?
- Có hai lần đăng ký trùng vào cùng lớp học phần hay hai lần học hợp lệ khác nhau?
- Có khoản học phí đã thanh toán ở mỗi hồ sơ không?
- Có kết quả thi hoặc quyết định công nhận tín chỉ đang mâu thuẫn không?
- Có tài khoản bị lộ hoặc đang bị tranh chấp quyền kiểm soát không?

Gộp người không đồng nghĩa gộp hai lần đăng ký thành một, cộng điểm hoặc tự xóa công nợ. Các xung đột học vụ và tài chính cần quyết định riêng theo đúng phạm vi thẩm quyền.

Nếu phát hiện gộp nhầm, phải xác định chủ thể của từng giao dịch dựa trên bằng chứng. Không thể chỉ tách lại họ tên trên màn hình rồi coi như đã khôi phục. Cần kiểm tra cả tài liệu đã phát hành, dữ liệu đã trao đổi và quyền mà mỗi tài khoản từng được cấp.

## 10. Ngoại lệ dễ làm hỏng lịch sử

### 10.1. Hai yêu cầu cùng sửa một thuộc tính

YC-018 và YC-019 cùng đề nghị hai ngày sinh khác nhau dựa trên cùng phiên bản hồ sơ ban đầu. Nếu YC-018 được áp dụng trước, YC-019 không được âm thầm ghi đè chỉ vì được duyệt muộn hơn.

Cần xác định phiên bản hồ sơ mà mỗi yêu cầu đã đối chiếu. Yêu cầu dựa trên dữ liệu cũ phải được xem xét lại, ghi rõ đã thay đổi căn cứ hay bị thay thế.

### 10.2. Thay đổi ngay trước kỳ thi

Không giải quyết bằng cách sửa trực tiếp danh sách thi đã chốt mà không báo bộ phận tổ chức thi. Cần liên kết tên cũ và mới cho người có nhiệm vụ xác minh thí sinh, giữ mã dự thi và bảo vệ dữ liệu khỏi người không có thẩm quyền.

Nếu phải lập bản điều chỉnh danh sách, lưu phiên bản và căn cứ. Không tự đổi mã phách hoặc mở thông tin ẩn danh chấm thi để thuận tiện cho việc sửa tên.

### 10.3. Người học còn thiếu bằng chứng

Thông tin đề nghị có thể được tiếp nhận ở trạng thái chờ bổ sung. Không biến nó thành tên chính thức chỉ vì đã hết thời gian chờ, trừ khi chính sách có quy định rõ một cơ chế ra quyết định phù hợp.

Nếu có tên hiển thị tự khai, phải phân biệt rõ với định danh đã xác minh. Các tài liệu chính thức không được vô tình lấy giá trị tự khai thay cho giá trị được phê duyệt.

### 10.4. Hệ thống nhận dữ liệu chưa cập nhật

Một thay đổi được áp dụng ở hệ thống hồ sơ nhưng bị từ chối ở hệ thống thi cần trạng thái xử lý tiếp, người phụ trách và cơ chế đối soát. Việc gửi lại phải tham chiếu cùng mã thay đổi, không tạo thêm một người hoặc một yêu cầu định danh mới.

Nếu sự cố xảy ra trước mốc chốt quan trọng, quy trình phải có cách báo ngoại lệ và xử lý tác nghiệp được phê duyệt. Không báo “hoàn tất” chỉ vì thông báo cập nhật đã được gửi đi.

## 11. Mô hình thông tin nghiệp vụ tối thiểu

Có thể hình dung các quan hệ sau, chưa cần quyết định bảng cơ sở dữ liệu:

```text
Cơ sở đào tạo
  └─ Người học: mã ổn định trong phạm vi cơ sở
      ├─ Các phiên bản định danh
      ├─ Các giấy tờ và kết luận xác minh
      ├─ Các yêu cầu điều chỉnh → quyết định → lần áp dụng
      ├─ Các tài khoản truy cập
      └─ Các hồ sơ theo học
          ├─ Khóa + phiên bản chương trình áp dụng
          ├─ Các mã sinh viên theo quy tắc của cơ sở
          └─ Liên kết tới lần đăng ký, lần thi, kết quả, học phí

Tài liệu đã phát hành
  ├─ Liên kết tới đúng chủ thể/hồ sơ
  ├─ Bản chụp dữ liệu tại lần phát hành
  └─ Quyết định đính chính/cấp lại, nếu có
```

Những ràng buộc cần diễn đạt rõ trong đặc tả:

- Mỗi thay đổi đã áp dụng phải có yêu cầu hoặc căn cứ nghiệp vụ hợp lệ và phiên bản chính sách.
- Không có hai giá trị cùng được coi là hiện hành của cùng thuộc tính đơn trị trong cùng phạm vi, trừ trường hợp chính sách xác định rõ nhiều giá trị song song.
- Một yêu cầu có nhiều trường thay đổi phải xác định được chúng được duyệt cùng nhau hay từng trường; không áp dụng một phần một cách không được thông báo.
- Người học không được dùng luồng tự cập nhật liên hệ để thay đổi khóa, chương trình hoặc kết quả thi.
- Mã cũ sau cấp lại hoặc hợp nhất phải được kiểm soát tra cứu và cấp lại; không tái sử dụng tùy tiện làm dữ liệu cũ trỏ sang người khác.
- Một lần áp dụng có thể tác động nhiều hồ sơ theo học, nhưng chỉ trong phạm vi đã xác minh và được phê duyệt.

## 12. Quyền truy cập và giới hạn sử dụng dữ liệu

Hồ sơ cá nhân phục vụ nhiều đơn vị nhưng không cần được mở toàn bộ cho tất cả mọi người.

| Vai trò | Phạm vi phù hợp trong ví dụ MH |
|---|---|
| Người học | Xem hồ sơ của mình, gửi đề nghị và theo dõi kết quả theo chính sách |
| Bộ phận hồ sơ | Xem bằng chứng cần thiết, xác minh và xử lý trong phạm vi được giao |
| Người phê duyệt | Xem đủ căn cứ ra quyết định; không tự duyệt yêu cầu do mình lập theo HS-NH/2026.1 |
| Giảng viên | Thông tin nhận diện cần thiết cho lớp; không mặc định xem toàn bộ giấy tờ hoặc tên cũ |
| Bộ phận tổ chức thi | Dữ liệu cần để kiểm soát danh sách và nhận diện, tuân theo cơ chế bảo mật thi |
| Bộ phận tài chính | Thông tin phục vụ khoản thu và chứng từ; không mặc định truy cập mọi bằng chứng định danh |
| Đơn vị nhận dữ liệu bên ngoài | Chỉ dữ liệu thuộc mục đích và phạm vi chia sẻ đã được cho phép |

Cần phân biệt quyền sửa, quyền duyệt, quyền xem giá trị hiện tại và quyền xem lịch sử. Khả năng xuất danh sách cũng là một quyền cần quản lý.

Thông báo về thay đổi định danh nên tham chiếu mã yêu cầu và kết quả xử lý. Không cần gửi cả giá trị giấy tờ cũ/mới qua email hoặc hiện thông tin nhạy cảm trên thông báo màn hình khóa. Nếu thay đổi kênh liên hệ đồng thời là thay kênh khôi phục tài khoản, phải áp dụng thêm kiểm soát xác thực phù hợp, tránh để người chiếm tài khoản tự sửa danh tính.

Nhật ký truy vết không thay thế được chính sách bảo vệ dữ liệu. Cơ sở cần xác định thời hạn lưu, phạm vi truy cập, cách che dữ liệu, việc xử lý yêu cầu của chủ thể dữ liệu và điều kiện chia sẻ theo pháp luật áp dụng. Không tự đặt một thời hạn chung cho tất cả giấy tờ và mọi loại hồ sơ đào tạo.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng họ tên hoặc số giấy tờ làm khóa nối bảng điểm | Coi thuộc tính có thể đổi là mã chủ thể; đổi tên làm mất liên kết kết quả hoặc ghép nhầm người trùng tên | Sai: nối KQ-009 bằng chuỗi tên. Đúng: nối NH-0001845 và hồ sơ theo học, giữ tên trong bản chụp khi phát hành |
| Sửa ngày áp dụng thành ngày có hiệu lực trong bằng chứng | Trộn hai trục thời gian; báo cáo thể hiện nhà trường đã biết một thông tin trước khi thực sự tiếp nhận | Ghi riêng hiệu lực 01/09, tiếp nhận 12/09 và áp dụng 15/09; chọn trục thời gian theo câu hỏi báo cáo |
| Thay hàng loạt tên trong mọi tài liệu đã ký | Nhầm dữ liệu hiện tại với bản phát hành; mất khả năng chứng minh tài liệu cũ đã ghi gì | Giữ KQ-009 nguyên bản; lập việc xét đính chính/cấp lại theo thẩm quyền và nối quyết định với từng bản phát hành |
| Gộp hồ sơ chỉ vì trùng email và ngày sinh | Dùng dấu hiệu tương đồng thay cho kết luận xác minh; có thể chuyển điểm và công nợ của người khác | Chỉ đánh dấu nghi trùng, đối chiếu bằng chứng chủ thể; trước gộp phải phê duyệt phương án liên kết và đối soát học vụ, tài chính, tài khoản |
| Báo hoàn tất ngay khi hệ thống hồ sơ đổi tên | Không theo dõi tác động; bộ phận thi vẫn sử dụng danh sách cũ mà không biết có việc cần xử lý | Tách kết quả áp dụng khỏi kết quả đối soát, ghi người phụ trách và xác nhận từng việc bắt buộc; THI-081A chưa xử lý thì việc tác động còn mở |
| Phê duyệt yêu cầu cũ mà không xem phiên bản hiện tại | Mặc định yêu cầu đến sau đúng hơn; ghi đè kết luận đã xác minh hoặc tạo hai giá trị hiện hành | Lưu phiên bản đối chiếu, kiểm tra lại khi duyệt và khi áp dụng; yêu cầu lỗi thời phải xác minh lại, bị thay thế hoặc từ chối có căn cứ |
| Xóa mọi bằng chứng cũ hoặc giữ mọi bản sao mãi mãi | Coi truy vết chỉ là giữ/xóa tệp; vừa có thể mất căn cứ, vừa lưu dữ liệu quá phạm vi cần thiết | Tách tham chiếu lịch sử khỏi quyền đọc nội dung, áp dụng lịch lưu theo loại hồ sơ và chính sách có hiệu lực; ghi quyết định xử lý dữ liệu và không mở toàn bộ giấy tờ cho giảng viên |

## Bài thực hành

Các bài độc lập với nhau; mọi mã và chính sách của MH đều là dữ liệu giả định. Không cần áp dụng kết quả bài trước để giải bài sau.

### Bài 1. Xác định đúng đối tượng và phạm vi sửa

MH quản lý người NH-0040, có hai hồ sơ theo học: HTH-A thuộc khóa 2026, chương trình CNTT-2026.1; HTH-B thuộc khóa 2025, chương trình NNA-2025.2. HTH-A dùng mã SV-A, HTH-B dùng mã SV-B. Người học đăng nhập bằng TK-40, đề nghị đổi địa chỉ nhận thư và xin tự sửa chương trình HTH-A thành CNTT-2027.1. HS-NH/2026.1 cho tự cập nhật địa chỉ sau kiểm tra kênh liên hệ, nhưng không cho tự sửa liên kết học vụ.

**Đầu ra:** Lập bảng xác định số người, số hồ sơ theo học, mã sinh viên và tài khoản; nêu cách xử lý từng đề nghị và bốn loại liên kết không được tự động thay đổi. Giải thích tại sao hai chương trình không phải căn cứ tự tạo hai người.

### Bài 2. Tái hiện lịch sử theo hai trục thời gian

Tại MH, người NH-0050 có tên cũ Lê Hạ; bằng chứng chấp nhận cho biết tên mới Lê Thu Hạ có hiệu lực 02/10/2026. Yêu cầu YC-050 được nhận 10/10 và áp dụng 12/10 theo HS-NH/2026.1. Danh sách thi DS-050 chốt 06/10 dùng tên Lê Hạ, được giữ nguyên bản chụp; chưa có quyết định điều chỉnh danh sách. Không có thay đổi tên nào khác.

**Đầu ra:** Ghi riêng ba mốc tiếp nhận, hiệu lực, áp dụng; trả lời tên hiện tại sau 12/10, tên có hiệu lực vào 06/10 theo bằng chứng hiện biết, và tên thực sự nằm trên DS-050. Nêu việc cần làm thay vì sửa âm thầm DS-050.

### Bài 3. Xử lý các ngoại lệ sau một lần điều chỉnh

Tiếp tục sử dụng dữ kiện NH-0001845, YC-017 và HS-NH/2026.1 ở mục 8. Giả sử vào ngày 16/09/2026:

1. Hệ thống hồ sơ đã hiển thị tên Nguyễn Minh Anh, nhưng hệ thống thi vẫn giữ tên Nguyễn Minh An trên THI-081A.
2. Một nhân viên đề nghị xóa GIAYTO-A khỏi toàn bộ lịch sử vì “đã có giấy tờ mới”.
3. Một hồ sơ mới NH-0002999 có cùng ngày sinh và email liên hệ với NH-0001845 nhưng chưa có bằng chứng kết luận là cùng người.
4. Một yêu cầu YC-020 được lập trước khi YC-017 áp dụng, đề nghị sửa tên thành Nguyễn Minh Ánh. YC-020 chưa được duyệt.
5. Người học đang đứng thứ hai trong danh sách chờ lớp LHP-JAVA-02 và có một kết quả công nhận tín chỉ mang tên Nguyễn Minh An.

**Đầu ra:** Lập bảng việc đã xong/việc còn mở, hành động kế tiếp và các liên kết phải lưu. Trả lời đủ năm điểm sau:

- Việc nào đã hoàn tất và việc nào còn phải theo dõi?
- Có nên xóa giấy tờ cũ hoặc tự gộp NH-0002999 không?
- YC-020 cần được xử lý như thế nào trước khi phê duyệt?
- Thứ tự danh sách chờ và quyết định công nhận tín chỉ có tự mất hiệu lực không?
- Cần ghi những liên kết nào để giải thích được các tên khác nhau trên hồ sơ và tài liệu?

### Bài 4. Thiết kế nghiệm thu yêu cầu nhiều thuộc tính

Tại MH, YC-060 của NH-0060 được tiếp nhận khi hồ sơ ở phiên bản V8, xin đổi ngày sinh và email khôi phục tài khoản. Bằng chứng ngày sinh chưa đủ; địa chỉ email mới chưa được kiểm tra quyền kiểm soát. Trong lúc YC-060 chờ xác minh, yêu cầu độc lập YC-061 đã sửa tên và đưa hồ sơ lên V9. Theo quy tắc bổ sung giả định của HS-NH/2026.1 cho bài này: yêu cầu nhiều trường chỉ được áp dụng khi mọi trường đều đủ điều kiện, không áp dụng từng phần; trường dùng khôi phục tài khoản phải qua kiểm tra xác thực riêng; mọi yêu cầu phải đối chiếu lại nếu phiên bản hồ sơ đã thay đổi.

Sau khi đủ bằng chứng, đã xác minh lại V9 và phê duyệt, việc áp dụng YC-060 thành công tại hồ sơ; hệ thống tài khoản chưa xác nhận nhận thay đổi. Một thông báo cùng mã thay đổi được gửi hai lần.

**Đầu ra:** Viết ít nhất bốn tiêu chí Given–When–Then phủ: chờ đủ điều kiện, xung đột phiên bản, xác thực email khôi phục và đối soát thông báo lặp. Nêu điều kiện kết thúc toàn bộ xử lý; không cho phép sửa tên đã chấp nhận bởi YC-061 hoặc tạo NH mới để vượt xung đột.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Có một người NH-0040, hai hồ sơ theo học HTH-A/HTH-B, hai mã SV-A/SV-B và một tài khoản TK-40. Chương trình là quan hệ theo học, không phải danh tính của hai con người khác nhau. Cập nhật địa chỉ đi qua luồng liên hệ theo HS-NH/2026.1; đề nghị đổi chương trình không được áp dụng qua luồng cá nhân, phải chuyển nghiệp vụ học vụ có thẩm quyền. Giữ bốn nhóm liên kết: (1) người với hai hồ sơ, (2) mã sinh viên với đúng hồ sơ, (3) khóa và phiên bản chương trình của từng hồ sơ, (4) tài khoản với chủ thể và phạm vi quyền. Nếu có đăng ký hoặc kết quả, chúng cũng tiếp tục thuộc hồ sơ ban đầu cho tới khi có quyết định nghiệp vụ riêng.

**Bài 2.** Tiếp nhận 10/10; hiệu lực 02/10; áp dụng 12/10. Sau áp dụng, tên hiện tại là Lê Thu Hạ. Theo bằng chứng hiện biết, tên có hiệu lực ngày 06/10 cũng là Lê Thu Hạ; trên DS-050 vẫn là Lê Hạ vì đó là dữ liệu nhà trường đã dùng khi chốt. Ghi liên kết chủ thể, yêu cầu, bằng chứng và bản chụp; chuyển việc tới bộ phận tổ chức thi để quyết định cách nhận diện và điều chỉnh nếu cần. Không lùi ngày áp dụng hay tự sửa bản chụp vì sẽ làm sai dấu vết thời điểm biết thông tin.

**Bài 3.** Kết quả đối chiếu các tình huống:

- YC-017 đã áp dụng ở hệ thống hồ sơ, nhưng việc xử lý tác động tới hệ thống thi chưa hoàn tất. Cần theo dõi THI-081A và thực hiện điều chỉnh danh sách theo quy trình thi; không tạo một lần thi mới.
- Không xóa toàn bộ dấu vết GIAYTO-A theo đề nghị tiện tay. Giữ quan hệ thay thế và xử lý phần dữ liệu cần lưu hoặc cần loại bỏ theo chính sách, quyền hạn và thời hạn áp dụng.
- NH-0002999 là ứng viên nghi trùng, chưa đủ căn cứ để gộp. Cần xác minh chủ thể và đánh giá tác động trước quyết định.
- YC-020 phải được đối chiếu với phiên bản hồ sơ hiện tại và bằng chứng của YC-017. Không phê duyệt như thể tên trước đó chưa thay đổi.
- Thứ tự danh sách chờ không bị đặt lại chỉ vì đổi tên. Quyết định công nhận tín chỉ không tự mất hiệu lực; phải xác minh rằng bằng chứng và quyết định thuộc cùng người, giữ tham chiếu và xử lý đính chính nếu cần.
- Liên kết cốt lõi gồm mã người, hồ sơ theo học, phiên bản định danh, giấy tờ cũ/mới, yêu cầu, quyết định, thời điểm hiệu lực/ghi nhận và bản phát hành tài liệu. Cách dùng tín chỉ vẫn đối chiếu CNTT-2026.1 và quy chế công nhận tương ứng.

**Bài 4.** Một bộ tiêu chí phù hợp:

| Mã | Given | When | Then và lý do |
|---|---|---|---|
| BT4-01 | Bằng chứng ngày sinh và xác thực email còn thiếu | YC-060 được đề nghị áp dụng | Giữ yêu cầu chờ bổ sung/xác minh, không áp dụng trường nào; chính sách của bài yêu cầu đủ điều kiện toàn bộ |
| BT4-02 | YC-060 dựa trên V8, hồ sơ đã là V9 do YC-061 | Xác minh hoặc chuẩn bị áp dụng | Đối chiếu lại V9 và ghi kết luận, duyệt trên căn cứ mới; không khôi phục tên cũ vì YC-060 không có phạm vi sửa tên |
| BT4-03 | Email mới là kênh khôi phục và chưa xác thực | Người xử lý muốn chấp thuận địa chỉ | Yêu cầu kiểm tra quyền kiểm soát và xác thực phù hợp; thông tin tự khai không đủ để trao quyền khôi phục tài khoản |
| BT4-04 | YC-060 đủ điều kiện, đã áp dụng tại hồ sơ; hệ thống tài khoản chưa xác nhận | Cùng tham chiếu thay đổi được gửi hai lần | Theo dõi tác động còn mở, nhận diện thông báo lặp và đối soát cùng một thay đổi; không tạo thêm người hay áp dụng hai lần, vì gửi thành công chưa chứng minh bên nhận đã xử lý |

Chỉ kết thúc toàn bộ sau khi có xác nhận xử lý bắt buộc của hệ thống tài khoản, kết quả đối soát và thông báo theo chính sách. Mốc áp dụng hồ sơ vẫn được giữ riêng; lỗi ở hệ thống nhận không phải lý do xóa lịch sử YC-060 hoặc YC-061.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một mã sinh viên không nhất thiết đại diện cho toàn bộ hoạt động của một người tại trường?
2. Sửa lỗi nhập tên và đổi tên có hiệu lực từ một ngày cụ thể khác nhau thế nào khi giải thích lịch sử?
3. Một giấy tờ mới có làm giấy tờ cũ và mọi bản chụp tài liệu trở nên vô nghĩa để truy nguyên không? Vì sao?
4. Nếu tên hiện tại đúng nhưng danh sách thi chưa được đối soát, có thể khẳng định yêu cầu đã đồng bộ toàn bộ không?
5. Vì sao đổi định danh không được tự đặt lại danh sách chờ hoặc gộp các lần học lại thành một lần đăng ký?
6. Khi thay chính sách hồ sơ, vì sao vẫn phải giữ chương trình của khóa và phiên bản quy chế học vụ riêng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mã sinh viên được cấp theo quy tắc của cơ sở, có thể gắn từng hồ sơ theo học hoặc có lịch sử cấp lại. Liên kết chủ thể ổn định ở cấp người mới giúp nối các hồ sơ mà không nhầm hai chương trình là hai người.
2. Sửa lỗi xác nhận giá trị đã ghi trước đó là sai; đổi tên thực tế xác định giá trị mới có hiệu lực từ một mốc và tên cũ có thể từng đúng. Cả hai đều phải lưu căn cứ và thời điểm ghi nhận, nhưng cách trả lời về tên có hiệu lực trong quá khứ khác nhau.
3. Không. Bằng chứng cũ và bản chụp giúp giải thích quyết định hoặc tài liệu trước đây; cần giữ quan hệ thay thế và quản lý quyền đọc, thời hạn lưu theo chính sách, thay vì xóa hết hoặc giữ mọi nội dung vô thời hạn.
4. Không. Áp dụng tại hồ sơ và xử lý tác động là hai kết quả khác nhau. Phải có xác nhận từ bộ phận thi hoặc quyết định không cần điều chỉnh có căn cứ mới kết luận việc bắt buộc đó đã xong.
5. Hàng chờ và lần đăng ký là các giao dịch có căn cứ riêng. Đổi tên chỉ điều chỉnh nhận diện cùng chủ thể, không tạo lại thời điểm gia nhập hàng chờ hay xóa sự tồn tại của từng lần học; nếu làm vậy sẽ thay đổi quyền lợi ngoài phạm vi quyết định.
6. Chính sách hồ sơ quyết định cách xác minh định danh, còn chương trình của khóa và quy chế học vụ quyết định điều kiện học tập. Trộn các phiên bản khiến một lần đổi tên vô tình đổi tiên quyết, cách dùng điểm hoặc tiêu chí tốt nghiệp mà không có quyết định học vụ hợp lệ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi yêu cầu chỉ rõ cơ sở, người, hồ sơ bị ảnh hưởng, thuộc tính và phiên bản chính sách dùng để xét.
- [ ] Người học, hồ sơ theo học, mã sinh viên, tài khoản và giấy tờ có định nghĩa, phạm vi và liên kết riêng; không dùng tên làm khóa chủ thể.
- [ ] Phân biệt cập nhật liên hệ, sửa lỗi, đổi định danh, nghi trùng và gộp/tách hồ sơ; mỗi loại có thẩm quyền phù hợp.
- [ ] Có giá trị trước/sau, bằng chứng, kết luận, người duyệt và các mốc hiệu lực, tiếp nhận, áp dụng để tái hiện hai trục thời gian.
- [ ] Kiểm tra phiên bản khi duyệt và khi áp dụng; thử tình huống yêu cầu dựa trên phiên bản cũ và xác nhận không ghi đè âm thầm.
- [ ] Sau đổi định danh, khóa và chương trình áp dụng, từng lần đăng ký, lần thi, thứ tự chờ và quyết định công nhận tín chỉ vẫn liên kết đúng chủ thể.
- [ ] Tài liệu đã phát hành có bản chụp và tham chiếu quyết định đính chính/cấp lại; không bị thay trực tiếp bằng dữ liệu hiện tại.
- [ ] Mỗi tác động bắt buộc tới hệ thống thi, tài chính hoặc tài liệu có người phụ trách và kết quả đối soát; gửi thông báo chưa được tính là hoàn tất.
- [ ] Thử gửi lại cùng một thay đổi và kiểm tra không tạo thêm người, nhân đôi lịch sử áp dụng hay giao dịch học vụ.
- [ ] Quyền xem lịch sử, xem bằng chứng, sửa, duyệt và xuất dữ liệu được phân biệt; thời hạn lưu, che dữ liệu và xử lý hết hạn được xác định theo loại hồ sơ.

## Kết luận

Hồ sơ cá nhân trong giáo dục cần bảo đảm vừa nhận diện đúng người, vừa giải thích được lịch sử. Trọng tâm là mã chủ thể ổn định, phân biệt người với hồ sơ theo học, phân loại đúng loại điều chỉnh, lưu bằng chứng và quyết định theo phiên bản chính sách, đồng thời kiểm soát tác động tới hoạt động đào tạo.

Một điều chỉnh tốt không chỉ làm cho tên hiện tại đúng. Nó còn giữ nguyên quyền lợi học tập hợp lệ, không chuyển kết quả sang sai người, không làm biến mất giao dịch cũ và cho phép nhà trường giải thích vì sao từng tài liệu đã được phát hành với thông tin tương ứng.

## Tài liệu tham khảo

- **PESC — College Transcript Standard**, tại [cổng chính thức PESC](https://pesc.org/). Tra mô hình trao đổi bảng điểm, thông tin người học và định danh liên quan để kiểm chứng liên kết chủ thể khi dữ liệu đi giữa các hệ thống; chuẩn trao đổi không tự quyết định thẩm quyền đổi tên tại MH.
- **1EdTech — Edu-API Specification**, tại [cổng chính thức 1EdTech](https://www.1edtech.org/). Tra các đối tượng người, định danh và quan hệ trong dữ liệu hành chính giáo dục để phân biệt chủ thể với lớp học, chương trình và liên kết học vụ khi tích hợp.
- **W3C — PROV-DM: The PROV Data Model**, [khuyến nghị chính thức W3C](https://www.w3.org/TR/prov-dm/). Tra cách mô tả thực thể dữ liệu, hoạt động tạo/thay đổi và tác nhân chịu trách nhiệm để thiết kế dấu vết của bằng chứng, quyết định và phiên bản định danh.

Các nguồn này hỗ trợ mô hình thông tin và truy nguyên, không thay thế quy chế của cơ sở hay pháp luật bảo vệ dữ liệu áp dụng. Khi đặc tả thật, cần ghi chính xác phiên bản chuẩn được dùng và các văn bản nội bộ có hiệu lực; HS-NH/2026.1 và CNTT-2026.1 trong bài chỉ là dữ liệu giả định.

