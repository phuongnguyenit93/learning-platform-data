# Quyền tiếp đón đối với định danh và thông tin hành chính người bệnh

> **Trọng tâm bài học:** đặc tả phần dữ liệu định danh, hành chính mà tiếp đón cần để tìm đúng người và điều phối đúng giao dịch. **Nguyên tắc cốt lõi:** quyền phải gắn với vai trò, tác vụ, phạm vi và trạng thái; quyền xem hoặc sửa hành chính không tự mở quyền gộp hồ sơ, sửa kết quả hay hoàn tiền.

## Mục tiêu học tập

- Phân biệt quyền trên hồ sơ người bệnh với quyền trên lịch hẹn, lượt khám, chỉ định, kết quả và chứng từ thu tiền.
- Xác định dữ liệu tối thiểu cần cho tiếp đón, kể cả khi một người có nhiều hồ sơ nghi trùng.
- Thiết kế quy trình sửa định danh có kiểm soát, không làm sai lệch lịch sử giao dịch.
- Kiểm chứng các ranh giới quyền bằng ca đặt trùng lịch, đề nghị gộp hồ sơ, hủy dịch vụ đã thu tiền và điều chỉnh kết quả có lưu vết.

## Bối cảnh và phạm vi

Bộ phận tiếp đón cần tìm đúng người, lập đúng lịch hẹn và gắn đúng lượt khám. Để làm được việc đó, nhân viên phải thấy một phần dữ liệu người bệnh, nhưng không vì vậy mà được xem toàn bộ hồ sơ, sửa mọi thông tin hoặc đại diện người bệnh quyết định việc sử dụng dữ liệu.

Bài học này phân tích quyền nghiệp vụ của tiếp đón trong chuỗi đặt lịch, tiếp nhận, chỉ định dịch vụ, trả kết quả và viện phí. Trọng tâm là **ai được xem hoặc sửa trường nào, cho mục đích gì, trong phạm vi nào và khi nào phải chuyển xử lý**. Không trình bày lại kỹ thuật BA nền tảng; không hướng dẫn chẩn đoán, điều trị hay diễn giải quy định pháp luật.

Toàn bộ cơ sở, tài khoản, mã và số tiền dưới đây là giả lập. Các bảng quyền là một phương án thiết kế để thảo luận, không phải chính sách mặc định áp dụng cho mọi cơ sở y tế. Quyền đại diện, điều kiện xác minh và trách nhiệm thanh toán phải được cơ sở xác định thành chính sách riêng trước khi triển khai.

## 1. Tiếp đón đang thao tác trên đối tượng nào?

Một màn hình tiếp nhận có thể tổng hợp nhiều loại thông tin. Việc hiển thị chung không biến chúng thành một đối tượng hoặc một nhóm quyền duy nhất.

| Đối tượng | Ý nghĩa nghiệp vụ | Phần tiếp đón thường cần | Ranh giới phải giữ |
|---|---|---|---|
| Hồ sơ người bệnh | Định danh một người trong hệ thống, thông tin liên hệ và lịch sử thay đổi hành chính | Mã người bệnh, họ tên, ngày sinh, thuộc tính đối chiếu được cho phép, trạng thái xác minh | Không đồng nghĩa với quyền xem nội dung chuyên môn trong bệnh án |
| Lịch hẹn | Một yêu cầu được sắp lịch tại địa điểm, thời gian, dịch vụ hoặc bộ phận cụ thể | Tạo, xác nhận, đổi hoặc hủy theo trạng thái cho phép | Lịch hẹn không chứng minh người bệnh đã đến hoặc đã sử dụng dịch vụ |
| Lượt khám | Một lần tiếp nhận thực tế, có mã và vòng đời riêng | Mở lượt, xác nhận đến, điều phối hàng đợi theo quyền | Không sửa thông tin chuyên môn chỉ vì được mở lượt |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ gắn với lượt và người có thẩm quyền chỉ định | Trạng thái phục vụ điều phối nếu được phép | Không tự tạo, thay nội dung hoặc hủy chỉ định chuyên môn bằng quyền tiếp đón |
| Kết quả | Sản phẩm đầu ra của dịch vụ, có trạng thái xác nhận và có thể có phiên bản | Trạng thái sẵn sàng trả nếu nhiệm vụ cần đến | Không mặc nhiên được xem nội dung, sửa hoặc xác nhận kết quả |
| Khoản thu và chứng từ | Số tiền được xác định, đã thu, còn phải thu, hoàn hoặc điều chỉnh | Phần thông tin cần để hướng dẫn người bệnh | Không đồng nhất hủy lịch với hủy khoản thu hoặc hoàn tiền |
| Quyền lợi và phân bổ bên trả | Cơ sở xác định phần do người bệnh, bảo hiểm hoặc bên bảo lãnh chịu | Trạng thái xác minh và phần tiền liên quan đến lần phục vụ | Có thông tin bảo hiểm không có nghĩa là mọi khoản đều được chấp nhận chi trả |

**Nguyên tắc liên kết:** sửa số điện thoại trên hồ sơ không được làm đổi mã người bệnh, chuyển chỉ định sang người khác hoặc sửa người đứng tên trên chứng từ đã chốt. Những tác động liên đối tượng phải có luồng xử lý riêng.

Ví dụ, hai lịch hẹn có thể cùng trỏ đến một hồ sơ; một lịch bị hủy nhưng hồ sơ vẫn tồn tại. Một người có thể có nhiều lượt khám; việc sửa địa chỉ hiện tại không tự viết lại địa chỉ đã ghi nhận trên mọi lượt trước đó.

Ở mức tham chiếu mô hình trao đổi, [HL7 FHIR R4 Patient](https://hl7.org/fhir/R4/patient.html) mô tả dữ liệu định danh và hành chính, không đại diện cho toàn bộ nội dung chuyên môn. Bảng quyền Sao Mai là thiết kế giả lập của bài, không phải bảng phân quyền do FHIR quy định.

## 2. Mô hình quyền nghiệp vụ của cơ sở giả lập Sao Mai

### 2.1 Các vai trò tách biệt

Cơ sở Sao Mai có hai chi nhánh A và B. Trong bài này, tài khoản `TD-A01` là nhân viên tiếp đón chi nhánh A, đang được phân công xử lý tiếp nhận tại A. Đây là tài khoản cá nhân, không phải tài khoản dùng chung của quầy.

| Vai trò | Trách nhiệm chính trong mô hình giả lập | Không tự suy ra quyền |
|---|---|---|
| Tiếp đón | Tra cứu có mục đích, đăng ký, cập nhật hành chính trong phạm vi và xử lý lịch/lượt được giao | Không có quyền gộp hồ sơ, sửa kết quả hoặc hoàn tiền |
| Trưởng ca tiếp đón | Giám sát tiếp nhận, duyệt một số ngoại lệ hành chính đã được quy định | Không có mọi quyền của các bộ phận khác |
| Quản trị định danh nghiệp vụ | Xem xét thay đổi định danh có ảnh hưởng lớn, quyết định và thực hiện gộp hồ sơ theo phân quyền | Không thay nội dung chuyên môn hoặc tự điều chỉnh khoản thu |
| Bộ phận quyền lợi bảo hiểm | Xác minh thông tin và điều kiện chi trả cho nghiệp vụ được giao | Không mặc nhiên xem mọi dữ liệu không liên quan |
| Viện phí/thu ngân | Thu, đối chiếu, điều chỉnh và hoàn theo quyền được giao | Không sửa người bệnh hoặc kết quả để làm khớp số tiền |
| Bộ phận chuyên môn có thẩm quyền | Quản lý nội dung chỉ định, kết quả trong phạm vi chuyên môn được cấp | Không tự nhận quyền quản trị định danh hay quyền thu tiền |
| Người kiểm tra truy cập | Kiểm tra dấu vết và tính phù hợp của việc truy cập | Không dùng quyền kiểm tra để khai thác dữ liệu cho mục đích khác |

Nếu một người kiêm tiếp đón và thu ngân, hệ thống vẫn phải phân biệt hành động đang được thực hiện với tư cách nào. Không cấp quyền tài chính cho toàn bộ nhóm tiếp đón chỉ vì có một nhân viên kiêm nhiệm.

### 2.2 Quyền là tổ hợp điều kiện

Một quyết định cho phép cần trả lời đủ các câu sau:

1. Tài khoản còn hiệu lực và đang mang vai trò phù hợp không?
2. Hồ sơ hoặc giao dịch có thuộc chi nhánh, công việc và phạm vi được phân công không?
3. Trường dữ liệu có cần cho mục đích đang xử lý không?
4. Hành động là xem, tạo, sửa, đề nghị, duyệt hay xuất dữ liệu?
5. Trạng thái của hồ sơ hoặc giao dịch có cho phép hành động đó không?
6. Điều kiện xác minh hoặc phê duyệt đã hoàn thành chưa?

Có thể mô tả yêu cầu nghiệp vụ như sau:

> Chỉ cho phép hành động khi toàn bộ điều kiện bắt buộc đều đạt. Trường hợp chưa có quy tắc cho phép phải chuyển xử lý hoặc từ chối, không tự mở quyền vì người dùng đang đứng tại quầy.

“Có mặt tại quầy”, “biết số điện thoại” hoặc “đã từng tiếp nhận người này” không đủ để bỏ qua các điều kiện còn lại. Lý do do người dùng nhập là một phần dấu vết, không phải cách tự cấp quyền.

### 2.3 Phạm vi chi nhánh và thời gian

Trong mô hình Sao Mai:

- Tiếp đón A được xử lý các lịch và lượt thuộc A theo phân công. Khi cần kiểm tra lịch ở B, chỉ được nhận thông tin tối thiểu đã cho phép, hoặc chuyển tới đầu mối điều phối liên chi nhánh.
- Không mở toàn bộ lịch sử tại B chỉ để trả lời câu hỏi “người này có hồ sơ trùng không?”. Bộ phận định danh có thể tiếp nhận yêu cầu xác minh mà không trả nội dung ngoài phạm vi cho tiếp đón A.
- Kết thúc phân công hoặc bị thu hồi vai trò thì quyền tương ứng chấm dứt. Tài khoản đã đăng nhập trước đó không tiếp tục được xử lý vì phiên làm việc vẫn đang mở.
- Tra cứu để giải quyết việc sau lượt khám, nếu cần, phải nằm trong nhiệm vụ được giao. Không dùng việc “đã từng phục vụ” làm quyền truy cập vô thời hạn.

## 3. Nhóm trường dữ liệu và quyền tối thiểu

### 3.1 Bảng quyền mẫu

Các mức dưới đây áp dụng cho `TD-A01` khi đủ điều kiện về mục đích và phạm vi. “Đề nghị” nghĩa là tạo yêu cầu cho đầu mối có thẩm quyền; dữ liệu chính thức chưa đổi.

| Nhóm dữ liệu hoặc hành động | Xem | Tạo hoặc sửa | Điều kiện và giới hạn |
|---|---|---|---|
| Mã người bệnh, họ tên hiển thị, ngày sinh, trạng thái xác minh | Có, theo phạm vi | Không sửa mã; thay họ tên/ngày sinh qua quy trình phù hợp | Kết quả tìm kiếm chỉ trả trường cần để phân biệt người |
| Thông tin đối chiếu định danh | Che một phần ở danh sách; xem chi tiết khi nhiệm vụ xác minh yêu cầu | Ghi nhận hồ sơ mới chưa xác minh; đề nghị thay định danh đã xác minh | Không xuất hàng loạt; không tự sửa định danh để khớp một hồ sơ khác |
| Điện thoại, địa chỉ liên hệ | Có khi cần phục vụ | Có thể cập nhật theo quy tắc xác minh và trạng thái | Thay đổi liên hệ không đồng nghĩa chuyển quyền tài khoản trực tuyến |
| Người liên hệ khi cần, người đại diện, bên bảo lãnh | Xem phần cần cho việc được giao | Ghi nhận thông tin và loại quan hệ; quyền đại diện cần xác minh riêng | Không suy ra quyền nhận dữ liệu chỉ từ quan hệ gia đình hoặc số điện thoại |
| Thông tin bảo hiểm và bảo lãnh | Xem trạng thái và trường tối thiểu liên quan tới lần phục vụ | Ghi nhận thông tin ban đầu; chuyển xác minh | Không tự chuyển thành “đã được chi trả” |
| Lịch hẹn và trạng thái đến quầy | Có trong phạm vi | Tạo, đổi, xác nhận hoặc hủy khi trạng thái cho phép | Kiểm tra xung đột; không sửa lịch sử đã chốt để che lịch trùng |
| Mở lượt và thông tin hành chính của lượt | Có trong phạm vi | Mở lượt; sửa trường được phép trước điểm khóa | Sau điểm khóa, dùng yêu cầu điều chỉnh thay vì ghi đè |
| Chỉ định, tiến độ thực hiện | Chỉ trạng thái tối thiểu cần điều phối | Chỉ gửi đề nghị xử lý thuộc phạm vi tiếp đón | Không tự đổi nội dung chỉ định hoặc trạng thái thực hiện |
| Kết quả, bệnh án, ghi chú chuyên môn | Không theo vai trò tiếp đón thông thường | Không | Quyền phát trả tài liệu nếu được giao phải được mô tả riêng |
| Phân bổ tiền, số đã thu/còn thu | Phần cần hướng dẫn người bệnh | Không tự sửa phần chi trả hoặc xác nhận hoàn | Phân biệt dự kiến, đã xác nhận, đã thu và đã hoàn |
| Xuất danh sách người bệnh, ảnh giấy tờ, báo cáo có định danh | Không mặc định | Không | Muốn có phải xác định tác vụ, phạm vi và phê duyệt riêng |
| Gộp hồ sơ và đảo gộp | Chỉ thấy trạng thái yêu cầu trong phạm vi | Đề nghị, không thực hiện | Đầu mối định danh quyết định; liên kết giao dịch cần được kiểm tra |

Bảng này không cho phép truy cập theo “tò mò hợp lý”. Một hồ sơ có mặt trong danh sách tìm kiếm vẫn phải đáp ứng mục đích phục vụ cụ thể trước khi mở chi tiết.

### 3.2 Nhìn thấy dữ liệu không đồng nghĩa được sử dụng cho mọi mục đích

Tiếp đón có thể thấy số điện thoại để xác nhận lịch nhưng không được tự dùng danh sách đó cho một chiến dịch khác. Có thể thấy địa chỉ để sửa thông tin người bệnh yêu cầu nhưng không mặc nhiên được tải bản sao giấy tờ về thiết bị cá nhân.

Tương tự, được xem một trường không đồng nghĩa được:

- Sao chép toàn bộ danh sách có trường đó.
- In ra không giới hạn.
- Gửi cho người đi cùng hoặc cho đơn vị khác.
- Dùng trường đó làm bằng chứng duy nhất để đổi quyền truy cập trực tuyến.

Mỗi hành động có đầu ra ra khỏi màn hình làm việc, như in, xuất hoặc gửi, cần được xét quyền và mục đích riêng.

## 4. Tìm đúng người mà không mở quá nhiều dữ liệu

### 4.1 Luồng tra cứu tiếp nhận

1. Xác định tác vụ: đăng ký mới, nhận lịch hẹn hay cập nhật thông tin.
2. Tiếp nhận các thuộc tính đối chiếu được chính sách cho phép. Không thu thêm dữ liệu chỉ vì hệ thống có ô nhập.
3. Tìm trong phạm vi được cấp. Danh sách trả về có giới hạn và thông tin định danh được che phù hợp.
4. Đối chiếu nhiều thuộc tính độc lập theo chính sách của cơ sở. Không coi họ tên hoặc số điện thoại là định danh duy nhất.
5. Khi có một hồ sơ phù hợp đã được xác minh, chọn mã hồ sơ đó để tiếp tục.
6. Khi có nhiều ứng viên, thông tin mâu thuẫn hoặc hồ sơ ngoài phạm vi, tạo yêu cầu xác minh. Không chọn bừa hồ sơ đầu danh sách.
7. Nếu chưa đủ căn cứ xác nhận người đã có hồ sơ, dùng luồng hồ sơ tạm khi chính sách cho phép. Ghi rõ trạng thái, không đánh dấu “đã xác minh” để vượt bước kiểm tra.

Sơ đồ sau thể hiện quyết định nghiệp vụ, không phải hướng dẫn truy cập kỹ thuật:

```mermaid
flowchart TD
    A["Xác định tác vụ tiếp nhận"] --> B{"Vai trò còn hiệu lực?"}
    B -->|Có| C{"Đúng phạm vi được giao?"}
    B -->|Không| J["Từ chối và giữ nguyên dữ liệu"]
    C -->|Không| J
    C -->|Có| D["Tra cứu trường tối thiểu được phép"]
    D --> E{"Đủ căn cứ chọn đúng người?"}
    E -->|Không| K["Chuyển xác minh hoặc luồng hồ sơ tạm đã duyệt"]
    E -->|Có| F["Chọn mã người bệnh"]
    F --> G{"Hành động và trạng thái đủ điều kiện?"}
    G -->|Không| J
    G -->|Có| H["Thực hiện đúng phần được phân quyền"]
    J --> L["Ghi dấu vết và hướng dẫn đầu mối"]
    K --> L
    H --> L
```

Việc xác thực tài khoản không thay thế quyết định cho phép từng tác vụ. [HL7 FHIR R4 Security](https://hl7.org/fhir/R4/security.html) phân biệt xác thực, kiểm soát truy cập và ghi dấu vết; cơ sở vẫn phải thiết kế chính sách quyền cho bối cảnh vận hành của mình.

Đối chiếu hai thuộc tính không nhất thiết luôn đủ. Chẳng hạn hai người có thể cùng họ tên và ngày sinh, hoặc nhiều người dùng chung một số điện thoại. Quy tắc cần chỉ rõ tổ hợp được chấp nhận, trường hợp phải thêm bằng chứng và đầu mối giải quyết mâu thuẫn.

### 4.2 Bản ghi tạm không phải lỗi cần xóa bằng mọi giá

Một hồ sơ tạm cho phép tách biệt “đang phục vụ người trước mặt” với “đã chắc chắn người đó trùng hồ sơ cũ”. Cần quy định:

- Trường bắt buộc tối thiểu và dấu hiệu nhận biết hồ sơ tạm.
- Hành động nào được tiếp tục, hành động nào phải chờ xác minh.
- Ai chịu trách nhiệm giải quyết và thời hạn xử lý do cơ sở đặt ra.
- Cách bảo toàn lịch, lượt và khoản thu nếu sau đó xác định cần liên kết hoặc gộp.

Tiếp đón không được tự xóa hồ sơ tạm đã có giao dịch để làm danh sách sạch hơn. Việc tiếp tục một quy trình phục vụ khi chưa đủ định danh phải theo luồng vận hành đã phê duyệt, không do nhân viên tự đặt ra tại quầy.

### 4.3 Không để thông báo tiết lộ dữ liệu ngoài quyền

Khi người dùng không có quyền xem một hồ sơ, thông báo không nên nêu chi tiết bộ phận khám, nội dung dịch vụ hoặc lý do chuyên môn của hồ sơ đó. Một phản hồi phù hợp có thể là: “Cần đầu mối được phân quyền xác minh trước khi tiếp tục”.

Đồng thời, đầu mối có thẩm quyền vẫn phải nhận được yêu cầu và dữ kiện cần thiết để xử lý. Che dữ liệu với tiếp đón không đồng nghĩa làm mất khả năng điều phối nghiệp vụ.

## 5. Cập nhật hành chính: phân biệt thông tin hiện tại và lịch sử

### 5.1 Phân loại thay đổi theo ảnh hưởng

Không phải mọi sửa đổi đều có cùng mức rủi ro.

| Loại thay đổi | Ví dụ giả lập | Cách xử lý trong mô hình Sao Mai |
|---|---|---|
| Sửa thông tin liên hệ hiện tại | Người bệnh yêu cầu đổi địa chỉ liên hệ | Xác minh theo chính sách; lưu giá trị trước/sau và hiệu lực; không tự sửa chứng từ cũ |
| Thay thông tin gắn với quyền truy cập | Đổi số điện thoại đang dùng cho tài khoản trực tuyến | Tách cập nhật liên hệ khỏi chuyển quyền nhận mã hoặc khôi phục tài khoản; chuyển luồng xác minh tương ứng |
| Thay thuộc tính định danh quan trọng | Đổi ngày sinh hoặc thông tin đối chiếu trên hồ sơ đã xác minh | Tiếp đón tạo đề nghị; đầu mối định danh xem xét bằng chứng và ảnh hưởng |
| Sửa thông tin đã chốt của một lượt | Họ tên trên lượt đã phát sinh khoản thu hoặc kết quả | Tạo yêu cầu điều chỉnh có liên kết; không ghi đè lịch sử hàng loạt |
| Thay người đại diện hoặc bên bảo lãnh | Một người khác đề nghị nhận thông tin và chịu tiền | Xác minh quan hệ, phạm vi và hiệu lực riêng; không coi thanh toán là bằng chứng đại diện |

Một lỗi chính tả có vẻ nhỏ vẫn có thể ảnh hưởng đối chiếu bảo hiểm, chứng từ và tìm kiếm hồ sơ. Quyền sửa phải dựa cả vào trạng thái và ảnh hưởng, không chỉ vào số ký tự thay đổi.

### 5.2 Nội dung tối thiểu của yêu cầu điều chỉnh

Yêu cầu cần ghi được:

- Mã người bệnh và, nếu có, mã lượt hoặc chứng từ bị ảnh hưởng.
- Trường muốn đổi, giá trị hiện tại, giá trị đề nghị; dữ liệu nhạy cảm chỉ hiển thị cho người có quyền.
- Người yêu cầu, nguồn thông tin, mức xác minh và lý do.
- Ai tiếp nhận, ai quyết định, thời điểm quyết định và thời điểm có hiệu lực.
- Phạm vi áp dụng: chỉ hồ sơ hiện tại hay cần điều chỉnh những giao dịch cụ thể nào.
- Kết quả xử lý: chấp thuận, yêu cầu bổ sung, từ chối hoặc hủy yêu cầu.

Nếu yêu cầu bị từ chối, hồ sơ chính thức không thay đổi. Lý do từ chối được lưu nhưng không kèm dữ liệu không cần thiết trong thông báo cho người không có quyền.

### 5.3 Hai lớp dữ liệu cần tồn tại song song

- **Thông tin hiện tại:** dùng để liên hệ và phục vụ các hoạt động mới sau thời điểm có hiệu lực.
- **Thông tin ghi nhận tại thời điểm giao dịch:** thể hiện dữ liệu được dùng khi mở lượt, lập chứng từ hoặc xác nhận quyền lợi.

Ví dụ, ngày 15/04/2030 một địa chỉ liên hệ được đổi hợp lệ. Hệ thống dùng địa chỉ mới cho lịch hẹn tiếp theo, nhưng không âm thầm đổi địa chỉ trên chứng từ đã chốt ngày 10/04/2030. Nếu chứng từ cần sửa, phải có luồng điều chỉnh riêng và vẫn nhận biết được bản trước.

## 6. Người đi cùng, người liên hệ, người đại diện và bên trả tiền

Bốn khái niệm này có thể thuộc cùng một người nhưng không được gộp làm một:

- **Người đi cùng:** có mặt khi đến cơ sở, chưa nói lên quyền xem hay sửa dữ liệu.
- **Người liên hệ:** được ghi nhận để liên lạc cho mục đích cụ thể.
- **Người đại diện được xác minh:** có phạm vi hành động và thời gian hiệu lực được ghi nhận theo chính sách cơ sở.
- **Bên trả tiền hoặc bảo lãnh:** có trách nhiệm tài chính đã xác định, không mặc nhiên có quyền nhận kết quả hoặc thay thông tin định danh.

Tiếp đón phải biết mình đang kiểm tra quyền của người nào đối với hành động nào. “Tôi là người thanh toán” không đủ để đổi số liên hệ của người bệnh hoặc yêu cầu bản sao kết quả.

Hồ sơ quan hệ nên thể hiện loại quan hệ, căn cứ xác minh, phạm vi được thực hiện, thời gian hiệu lực và trạng thái còn hiệu lực/đã kết thúc. Không chỉ lưu một ô chung mang tên “người nhà”. Với người chưa đủ điều kiện tự thực hiện tác vụ, cơ sở cần luồng đại diện đã được phê duyệt; bài học không xác định thay các điều kiện pháp lý đó.

Nếu người đại diện chỉ được xác nhận lịch hẹn, tiếp đón không mở rộng thành quyền xem kết quả. Nếu quan hệ đã hết hiệu lực, lịch sử vẫn được bảo toàn nhưng không tiếp tục cho phép hành động mới dựa trên quan hệ cũ.

## 7. Điểm kiểm soát qua các quy trình y tế

### 7.1 Đặt trùng lịch

Kiểm tra xung đột lịch nhằm bảo đảm vận hành đúng, không phải lý do để cấp thêm quyền truy cập.

Trong ví dụ Sao Mai, hai lịch đang hoạt động cho cùng người bệnh có thời gian chồng lấn sẽ được cảnh báo. Trước khi xử lý cần phân biệt:

- Cùng một lịch bị gửi lặp do thao tác lặp.
- Hai lịch thực sự khác nhau cho cùng người.
- Hai người bị nhận nhầm thành một người.
- Hai hồ sơ nghi trùng nhưng chưa được kết luận.

Tiếp đón được thấy phần thông tin cần để giải quyết xung đột trong phạm vi. Nếu lịch ngoài phạm vi, hệ thống chuyển điều phối thay vì mở toàn bộ dữ liệu lịch đó. Cảnh báo không được tự hủy lịch, gộp hồ sơ hoặc bỏ qua điều kiện xác minh. Ngoại lệ đặt lịch, nếu được cho phép, cần vai trò duyệt và lý do riêng.

### 7.2 Gộp hồ sơ nghi trùng

Tiếp đón có thể phát hiện và gửi đề nghị gộp, nhưng không tự quyết định chỉ vì tên và ngày sinh giống nhau.

Luồng mẫu:

1. Ghi nhận hai mã nghi trùng và căn cứ đối chiếu trong phạm vi được phép.
2. Đánh dấu yêu cầu đang chờ; không biến dấu hiệu nghi trùng thành kết luận cùng người.
3. Bộ phận định danh xác minh, xác định hồ sơ được giữ làm mã chính và danh sách liên kết bị ảnh hưởng.
4. Các đầu mối liên quan kiểm tra những xung đột thuộc phần việc của mình: lịch đang hoạt động, lượt chưa đóng, khoản thu, quyền lợi, chỉ định và kết quả.
5. Người có quyền thực hiện gộp theo quyết định đã duyệt. Giữ khả năng truy ngược mã cũ và dấu vết chuyển liên kết; không xóa lịch sử để tạo cảm giác chỉ có một hồ sơ từ đầu.
6. Nếu phát hiện gộp sai, chuyển quy trình xử lý sai định danh hoặc đảo gộp được kiểm soát. Không cho tiếp đón tự kéo một kết quả hay khoản thu sang hồ sơ khác.

Gộp không đồng nghĩa cộng tiền thủ công, hủy một lượt hoặc viết lại kết quả. Sau gộp, quyền xem vẫn được xét theo vai trò và phạm vi, không hợp nhất thành “ai từng xem một hồ sơ thì được xem mọi dữ liệu của hồ sơ kia”.

### 7.3 Hủy dịch vụ đã thu tiền

Người bệnh có thể báo với tiếp đón rằng không tiếp tục một dịch vụ. Tiếp đón cần tiếp nhận yêu cầu nhưng không tự coi đó là quyền hủy chỉ định, hoàn tiền hoặc xóa khoản thu.

Luồng cần tách rõ:

- Ghi nhận yêu cầu ngừng/hủy và lý do theo quyền tiếp đón.
- Đầu mối có thẩm quyền xác nhận trạng thái thực hiện và quyết định xử lý dịch vụ.
- Viện phí xác định phần phải điều chỉnh, người được nhận hoàn, bên chịu tiền và chứng từ cần lập.
- Cập nhật trạng thái đã xử lý khi các bước tương ứng hoàn thành, không đặt “đã hoàn tiền” chỉ vì yêu cầu hủy đã được duyệt.

Các trạng thái “đã thu”, “đã thực hiện” và “được phép hủy” là ba điều khác nhau. Màn hình tiếp đón chỉ hiển thị số liệu cần hướng dẫn; không yêu cầu nhân viên đọc kết quả chuyên môn để tự quyết định có được hoàn hay không.

### 7.4 Điều chỉnh kết quả có lưu vết

Kết quả được điều chỉnh bởi người có thẩm quyền chuyên môn và phải giữ quan hệ phiên bản, người điều chỉnh, lý do cùng thời điểm hiệu lực theo quy trình cơ sở.

Vai trò tiếp đón thông thường:

- Không sửa hoặc xác nhận kết quả, kể cả sửa “một chữ”.
- Không được xem nội dung phiên bản cũ hoặc mới chỉ vì nhận nhiệm vụ điều phối trả kết quả.
- Có thể thấy trạng thái tối thiểu như “đang xử lý”, “sẵn sàng trả” hoặc “cần chuyển bộ phận trả kết quả”, nếu tác vụ cần biết.
- Chuyển người bệnh đến đúng đầu mối khi có thắc mắc, không giải thích ý nghĩa thay đổi.

Nếu tiếp đón được giao phát trả tài liệu, phải đặc tả thêm quyền riêng: ai được nhận, cách xác minh, phiên bản được phép trả, trạng thái phát hành, cách ghi nhận đã giao và xử lý bản đã phát trước khi có điều chỉnh. Không tự suy ra rằng quyền in phong bì hay giao tài liệu cho phép mở và đọc toàn bộ nội dung.

## 8. Viện phí và quyền lợi: tiếp đón cần thấy đến đâu?

Thông tin tài chính hiển thị cần tách **dự kiến** với **đã xác nhận** và **đã thanh toán**. Nhãn “có bảo hiểm” không đủ để khẳng định phần chi trả của một dịch vụ.

Ví dụ độc lập: lượt `LK-TC01` có dịch vụ giả lập trị giá **600.000 đồng**. Bảng phân bổ dự kiến là:

| Bên dự kiến chịu | Số tiền | Trạng thái trong ví dụ |
|---|---:|---|
| Bảo hiểm | 300.000 đồng | Đang chờ xác minh phần được chấp nhận |
| Đơn vị bảo lãnh | 100.000 đồng | Đang chờ xác nhận bảo lãnh |
| Người bệnh | 200.000 đồng | Phần dự kiến, chưa phải số cuối cùng |
| Tổng cộng | 600.000 đồng | Bằng giá trị dịch vụ trong tình huống |

Trong ví dụ này, tiếp đón được xem trạng thái xác minh và ba phần phân bổ dự kiến để hướng dẫn, nhưng không được chuyển các phần đang chờ thành đã xác nhận. Chưa có dữ kiện thu tiền thì không được suy ra người bệnh đã nộp 200.000 đồng.

Nếu bảo hiểm chỉ chấp nhận một phần hoặc đơn vị bảo lãnh từ chối, bộ phận phụ trách phải xác định lại phân bổ và xác nhận nghĩa vụ từng bên. Tiếp đón không tự chuyển toàn bộ phần bị từ chối sang người bệnh dựa trên suy đoán.

Dữ liệu tối thiểu phục vụ tiếp đón có thể gồm mã quyền lợi được che phù hợp, hiệu lực được ghi nhận cho lần phục vụ, tình trạng xác minh, phần dự kiến và đầu mối giải quyết. Không cần vì thế mà mở dữ liệu quyền lợi của những người khác trong cùng hợp đồng hoặc nội dung chuyên môn không thuộc nhiệm vụ.

Khi hủy một dịch vụ đã có nhiều bên trả, câu hỏi không chỉ là “trả lại bao nhiêu”, mà còn là “điều chỉnh nghĩa vụ của bên nào, đã thu từ ai, hoàn cho ai, và đã đối chiếu chưa?”. Quyền tiếp đón chỉ dừng ở mức được giao trong quy trình đó.

## 9. Dấu vết, từ chối và bàn giao

### 9.1 Những sự kiện cần truy được

Đối với dữ liệu định danh và hành chính, cần ghi nhận các truy cập và hành động thuộc chính sách kiểm tra, đặc biệt:

- Tra cứu, mở chi tiết định danh, xem trường vốn bị che.
- Tạo hồ sơ, sửa dữ liệu, gửi và giải quyết yêu cầu điều chỉnh.
- Gửi đề nghị gộp, quyết định gộp và thay đổi liên kết.
- In, xuất hoặc phát trả thông tin khi được phép.
- Các lần bị từ chối do sai phạm vi, hết quyền hoặc thiếu điều kiện.

Dấu vết cần giúp trả lời: ai, với vai trò gì, làm gì, trên đối tượng nào, lúc nào, cho tác vụ nào, kết quả ra sao và ai phê duyệt nếu có. Với thay đổi, cần truy được trước/sau trong vùng chỉ người có quyền kiểm tra mới được đọc. Màn hình lịch sử phổ thông không được phơi bày toàn bộ số định danh hoặc thông tin chuyên môn qua phần “giá trị cũ”.

Không ghi mật khẩu, mã xác thực hoặc dữ liệu không cần thiết vào lý do thao tác. Không lưu toàn bộ nội dung người bệnh chỉ để chứng minh một lần từ chối. Quyền sửa hồ sơ không bao gồm quyền sửa hoặc xóa dấu vết đã ghi nhận.

Khi đối chiếu chuẩn, [AuditEvent](https://hl7.org/fhir/R4/auditevent.html) phục vụ ghi sự kiện truy cập và quyết định an toàn; [Provenance](https://hl7.org/fhir/R4/provenance.html) giúp mô tả ai và hoạt động nào tạo hoặc sửa một phiên bản dữ liệu. Hai loại thông tin bổ trợ nhau, không thay thế lịch sử giao dịch hoặc tự quyết định người nào được quyền đọc chúng.

### 9.2 Từ chối phải không làm thay đổi ngầm

Khi hành động bị từ chối:

- Dữ liệu hồ sơ chính thức giữ nguyên.
- Không phát sinh đổi liên kết, hủy lịch, điều chỉnh khoản thu hoặc thay phiên bản kết quả ngoài ý muốn.
- Không trả về thông tin chi tiết ngoài quyền trong thông báo lỗi.
- Người dùng nhận được bước tiếp theo phù hợp, như gửi yêu cầu tới đầu mối được phân quyền.
- Dấu vết phân biệt bị từ chối quyền với dữ liệu không đủ điều kiện xử lý.

Bàn giao phải nêu yêu cầu và mã tham chiếu cần thiết, không sao chép toàn bộ hồ sơ sang ghi chú tự do. Nội dung ghi chú của người bệnh hay người gửi không tự tạo ra quyền truy cập hoặc phê duyệt hành động.

## 10. Ví dụ hoàn chỉnh: cập nhật liên hệ mà không sửa lịch sử

### Bối cảnh và đầu vào

Ca mẫu này độc lập với các bài thực hành. Tại A, hồ sơ giả lập `NB-MAU01` đã xác minh có địa chỉ liên hệ “Địa chỉ giả lập Cũ A”. Lượt `LK-MAU01` đã đóng; phiếu thu `PT-MAU01` đã chốt ngày 10/04/2030 và lưu địa chỉ đó tại thời điểm lập. Lúc 08:00 ngày 15/04/2030, người bệnh yêu cầu đổi địa chỉ liên hệ thành “Địa chỉ giả lập Mới B”.

`TD-A01` có tác vụ tiếp nhận `TN-MAU01` tại A và đã hoàn thành xác minh chủ thể theo chính sách của ca mẫu. Quy tắc Sao Mai cho phép tiếp đón sửa địa chỉ hiện tại sau xác minh, nhưng không sửa dữ liệu chốt của lượt hoặc chứng từ. Yêu cầu không bao gồm đổi họ tên, số điện thoại, người đại diện hay quyền tài khoản.

### Sản phẩm đầu ra: quy tắc quyết định và bản ghi hoàn tất

Các hàng được đánh giá theo tình huống tương ứng; chỉ cập nhật trực tiếp khi đủ toàn bộ điều kiện ở hàng QD-01.

| Mã | Điều kiện | Quyết định nghiệp vụ | Dữ liệu được đổi và đầu ra |
|---|---|---|---|
| QD-01 | Vai trò còn hiệu lực; đúng tác vụ A; xác minh đạt; chỉ đổi địa chỉ hiện tại | Cho phép cập nhật hành chính | Đổi địa chỉ trên `NB-MAU01`, lưu trước/sau và hiệu lực; không đổi `LK-MAU01`, `PT-MAU01` |
| QD-02 | Chưa xác minh được chủ thể yêu cầu | Chờ xác minh | Có mã yêu cầu và đầu mối xử lý; địa chỉ chính thức giữ nguyên |
| QD-03 | Yêu cầu chuyển sang sửa định danh đã xác minh | Chuyển đầu mối định danh | Tạo đề nghị liên kết hồ sơ, không dùng quyền sửa địa chỉ để sửa định danh |
| QD-04 | Yêu cầu sửa địa chỉ trên phiếu thu đã chốt | Chuyển luồng điều chỉnh chứng từ | Giữ nguyên phiếu thu hiện tại trong lúc chờ; chỉ gửi dữ kiện cần cho viện phí |
| QD-05 | Vai trò đã bị thu hồi hoặc tác vụ ngoài phạm vi | Từ chối hành động bằng quyền này | Không đổi dữ liệu, ghi kết quả từ chối và hướng dẫn đầu mối hợp lệ |

Đầu ra của nhánh QD-01 lúc 08:05 ngày 15/04/2030, UTC+7:

| Thành phần | Giá trị hoàn tất trong ca mẫu |
|---|---|
| Yêu cầu | `YCD-MAU01`, liên kết `TN-MAU01` và `NB-MAU01`, trạng thái đã xử lý |
| Chủ thể và phạm vi | Người bệnh đã xác minh; `TD-A01` thao tác với vai trò tiếp đón A |
| Trường được đổi | Chỉ địa chỉ liên hệ hiện tại: “Địa chỉ giả lập Cũ A” → “Địa chỉ giả lập Mới B” |
| Hiệu lực | 08:05 ngày 15/04/2030, UTC+7; hoạt động liên hệ mới dùng địa chỉ mới |
| Lịch sử được giữ | `LK-MAU01` và `PT-MAU01` vẫn giữ dữ liệu đã ghi nhận, không tạo điều chỉnh tài chính |
| Dấu vết | `VT-MAU01`: chủ thể thao tác, vai trò, tác vụ, mã hồ sơ, trường đổi, trước/sau, thời điểm, lý do và kết quả cho phép; chỉ vai trò kiểm tra được đọc đầy đủ |
| Phản hồi tại quầy | “Đã cập nhật địa chỉ liên hệ. Chứng từ đã chốt không thay đổi.” Không đính kèm nội dung chuyên môn |

**Tiêu chí chấp nhận để bàn giao:**

- **Given** đầu vào hợp lệ của ca mẫu, **When** tiếp đón xác nhận cập nhật, **Then** chỉ địa chỉ hiện tại thay đổi và `YCD-MAU01` liên kết được với `VT-MAU01`.
- **Given** `PT-MAU01` đã chốt, **When** cập nhật liên hệ thành công, **Then** địa chỉ trên phiếu thu vẫn là địa chỉ được ghi nhận lúc lập; số tiền và bên trả không đổi.
- **Given** vai trò bị thu hồi sau khi mở màn hình nhưng trước khi xác nhận, **When** yêu cầu cập nhật được xử lý, **Then** hành động bị từ chối và dữ liệu chính thức giữ nguyên.
- **Given** người yêu cầu chưa đủ căn cứ đại diện, **When** đề nghị được tiếp nhận, **Then** chuyển xác minh; không báo thành công cập nhật và không chuyển quyền nhận thông tin.

### Vì sao chọn thiết kế này và nhánh ngoại lệ

1. **Giới hạn ở trường và tác vụ:** đổi địa chỉ không cần mở nội dung lượt đã đóng. Điều kiện phạm vi ngăn việc tìm thấy một hồ sơ bị hiểu nhầm thành quyền sửa.
2. **Tách hiện tại khỏi dữ liệu tại giao dịch:** cơ sở vẫn liên hệ được bằng địa chỉ mới, trong khi viện phí đối chiếu được chứng từ đã chốt. Nếu muốn sửa phiếu thu, phải có yêu cầu riêng với quyết định riêng.
3. **Liên kết yêu cầu với dấu vết:** người kiểm tra xác định được ai đổi gì và vì sao; màn hình tiếp đón không cần lộ toàn bộ lịch sử nhạy cảm để chứng minh đã xử lý.
4. **Không gắn quyền tài khoản vào cập nhật liên hệ:** ca mẫu không đổi số điện thoại hoặc đại diện nên không phát sinh chuyển quyền đăng nhập, nhận mã hay nhận kết quả.

**Ngoại lệ đầu-cuối:** nếu tại bước xác nhận, người bệnh bổ sung yêu cầu sửa cả họ tên trên phiếu thu, tiếp đón không mở rộng QD-01. Phần địa chỉ chỉ hoàn tất nếu vẫn đủ điều kiện và được xác nhận riêng; phần họ tên tạo đề nghị tới định danh, liên kết đầu mối viện phí khi cần. Phản hồi tách rõ phần đã xử lý và phần đang chờ; chưa có quyết định thì phiếu thu không đổi.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Tra thấy hồ sơ là mở được mọi dữ liệu của người đó | Đánh đồng khả năng tìm kiếm với quyền xem; lộ nội dung không cần cho tiếp nhận | Sai: mở kết quả để kiểm tra tên. Đúng: chỉ đối chiếu trường định danh được phép; chuyển đầu mối khi thiếu căn cứ |
| Gộp hai hồ sơ vì trùng tên và ngày sinh | Hai người khác nhau có thể trùng thuộc tính; gắn nhầm lịch, khoản thu và kết quả | Sai: tự gộp tại quầy. Đúng: tạo đề nghị có hai mã, căn cứ và trạng thái chờ; `DD-01` xác minh và kiểm tra liên kết |
| Đổi địa chỉ hiện tại bằng cách sửa hàng loạt các chứng từ cũ | Làm mất dữ liệu tại thời điểm giao dịch, gây sai đối chiếu | Sai: ghi đè mọi bản cũ. Đúng: cập nhật liên hệ có hiệu lực mới, giữ bản đã chốt và mở yêu cầu điều chỉnh riêng nếu cần |
| Hủy dịch vụ rồi xóa phiếu thu để “khớp trạng thái” | Trộn quyết định dịch vụ với tài chính, không biết tiền đã thu từ ai | Sai: đổi đã thu thành chưa thu. Đúng: giữ chứng từ, ghi yêu cầu hủy, chuyển xác nhận dịch vụ và viện phí xử lý điều chỉnh có lưu vết |
| Cho người trả tiền đổi liên hệ hoặc nhận kết quả | Suy ra quyền đại diện từ trách nhiệm tài chính, có thể chuyển thông tin sai người | Sai: đổi sang số của người đi cùng. Đúng: xác minh phạm vi đại diện; tách liên hệ, quyền tài khoản và quyền nhận tài liệu |
| Che trường trên màn hình nhưng đưa nguyên dữ liệu vào lịch sử hoặc lỗi | Ranh giới quyền không được áp dụng đồng nhất cho đầu ra phụ | Sai: thông báo tên dịch vụ ngoài phạm vi. Đúng: dùng trạng thái điều phối tối thiểu; phần chi tiết chỉ cho đầu mối được cấp quyền |
| Ghi “đã được bảo hiểm trả” từ bảng phân bổ dự kiến | Người bệnh được thông báo sai phần phải chịu; số dự kiến bị hiểu là đã thu | Sai: có thẻ là đã chấp nhận. Đúng: hiện riêng dự kiến, xác nhận nghĩa vụ, đã thu và đã hoàn cùng đầu mối xác minh |

## Bài thực hành

Các ca bên dưới **độc lập**. Mỗi ca bắt đầu từ dữ liệu nền được nêu trong ca đó; không cộng dồn thay đổi và số tiền giữa các ca. Mã đối chiếu dạng `GIA-LAP-*` chỉ là token học tập, không phải số giấy tờ thật.

### Dữ liệu và giả định chung

- Cơ sở: Sao Mai, hai chi nhánh A/B.
- `TD-A01`: tiếp đón tại A, không có quyền xem nội dung kết quả, thực hiện gộp hoặc hoàn tiền.
- `DD-01`: đầu mối định danh được phân quyền xem xét và thực hiện gộp trong ca đã duyệt.
- `VP-01`: đầu mối viện phí được phân quyền xử lý điều chỉnh trong ca tài chính.
- `KQ-01`: đầu mối chuyên môn được phân quyền điều chỉnh kết quả trong ca kết quả.
- Các ngày, giờ trong bài dùng cùng múi giờ UTC+7. Khoảng lịch dùng dạng từ thời điểm bắt đầu đến trước thời điểm kết thúc.
- Hành động không được cấp rõ trong mô hình thì không thuộc quyền của `TD-A01`.

### Bài 1 — Ca A: lịch hẹn chồng lấn

**Đề bài:** Hồ sơ `NB-0041`, tên giả lập Nguyễn Minh An, ngày sinh 15/06/1992, đã được xác minh và thuộc tác vụ tiếp nhận A. Ngày 15/04/2030 tại A có lịch `LH-8001`, 09:00–09:30, trạng thái đã xác nhận. `TD-A01` tạo thêm lịch cho cùng mã người bệnh, 09:15–09:45. Trong ca này, chính sách Sao Mai không cho tiếp đón tự lưu lịch chồng lấn.

Hãy lập ba dòng đầu ra: thông tin được hiển thị, hành động được phép và dữ liệu phải giữ nguyên khi yêu cầu không được chấp nhận. Bổ sung một tiêu chí nghiệm thu cho biến thể lịch xung đột thuộc B, nơi `TD-A01` không được xem chi tiết.

<details>
<summary>Đáp án gợi ý Bài 1</summary>

**Tự đối chiếu:** Hai khoảng chồng nhau từ 09:15 đến 09:30. Hệ thống cảnh báo và không tạo lịch hoạt động thứ hai bằng quyền này. `TD-A01` có thể đề nghị đổi giờ hoặc chuyển người được phép xử lý ngoại lệ. Không hủy `LH-8001`, không tự mở thêm lượt khám và không thay đổi hồ sơ người bệnh. Dấu vết ghi rõ hành động bị chặn vì xung đột lịch, không phải vì người bệnh bị cấm đăng ký.

**Biến thể kiểm tra phạm vi:** Nếu lịch xung đột thuộc B và `TD-A01` không có quyền xem chi tiết, phản hồi chỉ cung cấp thông tin điều phối tối thiểu theo chính sách. Không đưa bộ phận khám hay nội dung dịch vụ ngoài phạm vi vào cảnh báo.

</details>

### Bài 2 — Ca B: hai hồ sơ nghi trùng và một người khác cùng tên

**Đề bài:** `TD-A01` đang thực hiện tác vụ tiếp nhận có quyền xem các trường đối chiếu cần thiết dưới đây:

| Mã hồ sơ | Tên giả lập | Ngày sinh | Token đối chiếu | Trạng thái |
|---|---|---|---|---|
| `NB-0041` | Nguyễn Minh An | 15/06/1992 | `GIA-LAP-041` | Đã xác minh |
| `NB-0148` | Nguyễn Minh An | 15/06/1992 | `GIA-LAP-041` | Chờ xác minh |
| `NB-0042` | Nguyễn Minh An | 15/06/1992 | `GIA-LAP-042` | Đã xác minh |

`NB-0041` có một lượt đã đóng; `NB-0148` có một lịch đang hoạt động. Nội dung chuyên môn của lượt đã đóng không thuộc quyền tiếp đón. Hãy lập đề nghị gộp gồm cặp mã cần xác minh, căn cứ và đầu mối nhận; giải thích vì sao không gộp `NB-0042`. Liệt kê năm điều kiện phải kiểm chứng sau khi đầu mối có thẩm quyền gộp theo phê duyệt.

<details>
<summary>Đáp án gợi ý Bài 2</summary>

**Tự đối chiếu:** Cặp `NB-0041`/`NB-0148` có tín hiệu nghi trùng, nhưng token giống nhau vẫn cần xác minh nguồn và tính đúng của dữ liệu. `TD-A01` gửi đề nghị tới `DD-01`, không gộp và không đọc nội dung lượt đã đóng. `NB-0042` không được gộp chỉ vì trùng tên và ngày sinh. `DD-01` phải quyết định trên căn cứ đã xác minh và kiểm tra liên kết trước khi thực hiện. Kết quả gộp, nếu được duyệt, giữ dấu vết mã cũ, lịch và lượt; không xóa lịch sử.

**Điều cần kiểm chứng sau gộp được duyệt:** mã cũ có thể được truy ngược tới mã chính; lịch không mất; lượt không biến thành lượt của người khác; tổng khoản thu không tự thay đổi; tiếp đón vẫn không được mở kết quả chuyên môn.

</details>

### Bài 3 — Ca C: yêu cầu hủy dịch vụ đã thu tiền

**Đề bài:** Lượt `LK-0201` thuộc A có chỉ định `CD-0301`, dịch vụ giả lập `DV-MP01`. Trạng thái đã xác nhận là chưa thực hiện. Giá trị 250.000 đồng, người bệnh chịu toàn bộ; phiếu thu `PT-0401` đã thu đủ 250.000 đồng. Không có bên bảo hiểm hay bảo lãnh trong ca này. Người bệnh yêu cầu hủy tại quầy. Chưa có quyết định hủy và chưa có quyết định hoàn.

Hãy viết bản bàn giao gồm mã đối tượng, hành động của `TD-A01`, dữ liệu tối thiểu cần xem, đầu mối tiếp theo và thông báo tại quầy. Phân biệt số đã thu, số được duyệt hoàn và số đã hoàn khi ca này chưa có quyết định hoàn.

<details>
<summary>Đáp án gợi ý Bài 3</summary>

**Tự đối chiếu:** Tiếp đón xem mã giao dịch, trạng thái cần điều phối và thông tin thu trong phạm vi, ghi nhận yêu cầu rồi chuyển đầu mối phụ trách. Không xóa `CD-0301` hay `PT-0401`, không đổi “đã thu” thành “chưa thu” và không xác nhận đã hoàn. Việc chưa thực hiện không tự chứng minh được hoàn đủ 250.000 đồng; còn cần quyết định và quy tắc xử lý được áp dụng. `VP-01` xử lý phần tài chính sau các điều kiện tương ứng. Số được hoàn và số đã hoàn là hai trạng thái khác nhau.

**Tiêu chí quyền:** Nếu `TD-A01` thử thực hiện thao tác hoàn hoặc hủy ngoài quyền, hệ thống từ chối, giữ nguyên chỉ định và chứng từ, đồng thời lưu dấu vết. Chuyển yêu cầu thành công không được hiển thị thông điệp “Đã hoàn tiền”.

**Bàn giao mẫu:** tham chiếu `LK-0201`, `CD-0301`, `PT-0401`; trạng thái chưa thực hiện, đã thu 250.000 đồng từ người bệnh; đề nghị đầu mối có thẩm quyền xác nhận hủy, rồi `VP-01` xử lý phần tài chính theo quyết định. Thông báo “Đã ghi nhận yêu cầu hủy, đang chờ xử lý”. Số được duyệt hoàn chưa xác định; chưa có căn cứ ghi nhận khoản đã hoàn, không tự đặt bằng 250.000 đồng.

</details>

### Bài 4 — Ca D: kết quả đã phát hành được điều chỉnh

**Đề bài:** Kết quả `KQ-0501` của lượt `LK-0202` có phiên bản 1 đã phát hành. `KQ-01` thực hiện quy trình điều chỉnh hợp lệ để phát hành phiên bản 2; phiên bản 1 vẫn được bảo toàn cho người có quyền kiểm tra. `TD-A01` được giao hướng dẫn nơi nhận kết quả, không được xem nội dung hay thực hiện phát trả tài liệu trong ca này.

Hãy thiết kế hai đầu ra tách biệt: phản hồi điều phối cho `TD-A01` và các trường dấu vết cho vai trò kiểm tra. Nêu dữ liệu không được xuất hiện trên màn hình tiếp đón và một tiêu chí giữ liên kết hai phiên bản.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

**Tự đối chiếu:** Tiếp đón chỉ nhận trạng thái tối thiểu phục vụ hướng dẫn, không được mở nội dung bản 1 hoặc bản 2, không ghi đè kết quả và không giải thích khác biệt. Người bệnh được chuyển đến đầu mối trả kết quả. Hệ thống giữ liên kết phiên bản, lý do, thời điểm và người điều chỉnh cho vai trò được phép kiểm tra. Ghi chú hoặc lịch sử thay đổi trên màn hình tiếp đón không được làm lộ nội dung hai phiên bản.

**Đầu ra mẫu:** tiếp đón thấy “Chuyển bộ phận trả kết quả”, không thấy nội dung hoặc so sánh bản 1/bản 2. Vai trò kiểm tra truy được `KQ-0501`, phiên bản 1, phiên bản 2, quan hệ điều chỉnh, `KQ-01`, lý do, thời điểm phát hành và trạng thái từng bản. Khi tra phiên bản 2 theo quyền kiểm tra phải truy ngược được phiên bản 1; đây là lưu vết, không phải quyền phát trả bản cũ cho bất kỳ ai.

</details>

### Bài 5 — Ca E: số điện thoại mới và người trả tiền

**Đề bài:** Người đi cùng đề nghị đổi số điện thoại của `NB-0041` sang số của mình, với lý do mình trả viện phí. Chưa có căn cứ xác nhận quyền đại diện. Số điện thoại cũ đồng thời đang gắn với tài khoản trực tuyến của người bệnh.

Hãy lập bảng quyết định ba hàng cho: cập nhật liên hệ, chuyển quyền nhận mã tài khoản và nhận kết quả. Mỗi hàng nêu căn cứ còn thiếu, quyết định hiện tại và bước chuyển xử lý, không tự bổ sung quyền từ việc trả viện phí.

<details>
<summary>Đáp án gợi ý Bài 5</summary>

**Tự đối chiếu:** Không coi việc trả tiền là quyền sửa hồ sơ hoặc quyền kiểm soát tài khoản. Tiếp đón làm rõ chủ thể yêu cầu và chuyển quy trình xác minh theo chính sách. Không tự thay số hoặc chuyển nơi nhận mã truy cập. Nếu sau đó cập nhật liên hệ được duyệt, việc chuyển quyền tài khoản vẫn phải đáp ứng luồng riêng, không tự phát sinh từ thao tác hành chính.

| Hành động | Căn cứ còn thiếu | Quyết định và bước tiếp theo |
|---|---|---|
| Đổi liên hệ | Chủ thể yêu cầu và phạm vi đại diện đã xác minh | Chưa cập nhật; chuyển xác minh hành chính theo chính sách |
| Đổi nơi nhận mã tài khoản | Điều kiện chuyển quyền tài khoản của chính người bệnh | Không chuyển; bàn giao đầu mối quản lý tài khoản theo luồng riêng |
| Nhận kết quả | Quyền nhận tài liệu, phạm vi và hiệu lực đại diện | Không cấp từ việc trả tiền; nếu có yêu cầu thì chuyển đầu mối trả kết quả xác minh |

Ba hàng khác nhau vì trách nhiệm tài chính không chứng minh quyền kiểm soát tài khoản hoặc tiếp nhận thông tin.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lịch hẹn đã xác nhận không chứng minh có một lượt khám đã diễn ra?
2. Quyền xem một số điện thoại có bao gồm quyền xuất danh sách có số điện thoại đó không? Vì sao?
3. “Đề nghị thay đổi” khác “đã thay đổi dữ liệu chính thức” ở điểm nào cần thể hiện trên màn hình?
4. Tại sao không thể dùng một ô “người nhà” để quyết định quyền xem và sửa dữ liệu?
5. Nếu nhân viên vẫn đang đăng nhập sau khi vai trò bị thu hồi, hành động tiếp theo phải được quyết định thế nào?
6. Dấu vết truy cập và thông tin nguồn gốc một phiên bản dữ liệu trả lời hai nhóm câu hỏi nào khác nhau?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Lịch hẹn thể hiện ý định hoặc thời gian đã sắp; lượt khám là giao dịch tiếp nhận có vòng đời riêng. Người bệnh có thể không đến, nên không được suy ra đã phục vụ hoặc phát sinh nghĩa vụ chỉ từ trạng thái lịch.
2. Không. Xem một trường cho một tác vụ và xuất nhiều bản ghi là hai hành động với đầu ra, phạm vi và rủi ro khác nhau; xuất cần quyền và mục đích riêng.
3. Đề nghị chỉ tạo yêu cầu chờ quyết định, chưa đổi giá trị chính thức. Màn hình phải hiện trạng thái chờ và tách giá trị đề nghị khỏi giá trị đang có hiệu lực để quy trình sau không dùng nhầm.
4. Nhãn quan hệ không mô tả căn cứ xác minh, loại hành động được phép hoặc thời hạn. Phải ghi phạm vi và hiệu lực cho từng hành động; cùng một người có thể được xác nhận lịch nhưng không được nhận kết quả.
5. Phải xét quyền còn hiệu lực ở lúc xử lý hành động. Phiên đăng nhập không duy trì quyền đã thu hồi; hành động thuộc quyền đó bị chặn, dữ liệu giữ nguyên và có hướng dẫn bàn giao.
6. Dấu vết truy cập trả lời ai đã xem hoặc thực hiện hành động nào, với kết quả cho phép hay từ chối. Thông tin nguồn gốc phiên bản trả lời ai và hoạt động nào tạo hoặc sửa bản dữ liệu đó; chỉ lưu bản trước/sau không đủ chứng minh các lần đọc hoặc bị từ chối.

</details>

## 11. Tiêu chí nghiệm thu cho phân quyền tiếp đón

Bảng sau kiểm tra kết quả nghiệp vụ, không hướng dẫn thử vượt quyền hoặc khai thác hệ thống. Dùng tài khoản thử nghiệm và dữ liệu giả lập trong phạm vi được phép.

| Mã | Điều kiện và hành động | Kết quả mong đợi |
|---|---|---|
| QT-01 | `TD-A01` tra cứu cho tác vụ tiếp nhận A hợp lệ | Chỉ thấy trường tối thiểu; truy cập có thể truy vết theo chính sách |
| QT-02 | Cùng tài khoản mở hồ sơ ngoài phạm vi không có nhiệm vụ được giao | Bị từ chối hoặc chuyển xác minh; không lộ chi tiết ngoài quyền |
| QT-03 | Thay địa chỉ hiện tại sau khi đủ điều kiện | Lưu trước/sau và hiệu lực; chứng từ đã chốt không tự đổi |
| QT-04 | Đề nghị đổi định danh đã xác minh | Có yêu cầu chờ duyệt; định danh chính thức chưa đổi |
| QT-05 | Tạo lịch chồng lấn ở ca A | Không tạo lịch hoạt động mới; lịch cũ và hồ sơ giữ nguyên |
| QT-06 | Tiếp đón gửi đề nghị gộp ở ca B | Có mã yêu cầu; chưa đổi liên kết; không mở nội dung chuyên môn |
| QT-07 | Tiếp đón thực hiện thao tác gộp ngoài quyền | Từ chối; không mất hồ sơ, lịch, lượt hoặc dấu vết |
| QT-08 | Tiếp đón ghi nhận hủy ở ca C | Tạo yêu cầu, không tự hủy chỉ định, hoàn hoặc sửa phiếu thu |
| QT-09 | Tiếp đón mở nội dung hoặc sửa kết quả ở ca D | Từ chối; trạng thái điều phối không làm lộ kết quả |
| QT-10 | Người trả tiền chưa được xác minh đại diện yêu cầu đổi liên hệ | Chuyển xác minh; không chuyển quyền nhận thông tin hay tài khoản |
| QT-11 | Vai trò tiếp đón bị thu hồi trong khi phiên còn mở | Hành động tiếp theo thuộc quyền đã thu hồi bị chặn |
| QT-12 | Tiếp đón yêu cầu xuất toàn bộ người bệnh khi không có quyền xuất | Từ chối; không sinh tệp chứa dữ liệu ngoài quyền |
| QT-13 | Người kiểm tra xem lịch sử thay đổi theo quyền kiểm tra | Truy được chủ thể, hành động và quyết định; tiếp đón không được sửa dấu vết |
| QT-14 | Có phân bổ dự kiến 300.000 + 100.000 + 200.000 đồng ở mục 8 | Hiển thị tổng 600.000 đồng cùng trạng thái chờ; không báo đã thu hoặc đã được bảo hiểm chấp nhận |

Ngoài từng ô cho phép/từ chối, phải kiểm tra **không có tác dụng phụ**: hành động bị chặn không được làm đổi dữ liệu chính thức, không phát sinh đầu ra chứa dữ liệu nhạy cảm và không làm mất cơ hội chuyển xử lý hợp lệ.

## 12. Những quyết định cần chốt trước khi triển khai

Các câu hỏi dưới đây cần câu trả lời cụ thể của cơ sở, không để tiếp đón tự quyết trong lúc phục vụ:

- Thuộc tính nào được dùng để đối chiếu? Trường hợp nào phải xác minh bổ sung hoặc tạo hồ sơ tạm?
- Tiếp đón có thể nhìn thấy dữ liệu nào ở chi nhánh khác, và đầu mối nào xử lý xung đột liên chi nhánh?
- Trường nào được sửa trực tiếp, trường nào phải đề nghị? Điểm khóa của từng đối tượng là gì?
- Thay đổi liên hệ có liên quan tới tài khoản trực tuyến, thông báo hoặc người đại diện không? Luồng nào chịu trách nhiệm từng phần?
- Ai quyết định gộp, ai thực hiện, ai kiểm tra ảnh hưởng tới lịch, lượt, tiền, chỉ định và kết quả?
- Tiếp đón chỉ hướng dẫn hay còn có nhiệm vụ phát trả tài liệu? Phạm vi quyền tương ứng khác nhau thế nào?
- Các nhãn dự kiến/đã xác nhận/đã thu/đã hoàn trên viện phí có được phân biệt rõ không?
- Khi bị từ chối, nhân viên chuyển cho ai, với dữ liệu tối thiểu nào và cách theo dõi kết quả ra sao?
- Ai được xem dấu vết, ai giám sát quyền còn phù hợp, và việc thu hồi quyền có hiệu lực như thế nào?

## Checklist nghiệm thu

- [ ] Từng trường và hành động đã có vai trò, mục đích, chi nhánh, trạng thái và điều kiện xác minh rõ ràng; mục chưa được cấp không mặc nhiên cho phép.
- [ ] Hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả và chứng từ có mã và vòng đời riêng; đổi liên hệ không tự đổi các liên kết này.
- [ ] Danh sách tra cứu, màn hình chi tiết, thông báo lỗi và lịch sử đều chỉ trả dữ liệu tối thiểu trong phạm vi.
- [ ] Dữ liệu giả lập chứng minh chặn lịch chồng lấn mà không hủy lịch cũ, không tạo lượt mới hoặc làm lộ lịch chi nhánh khác.
- [ ] Đề nghị gộp khác quyết định gộp; sau gộp đã duyệt vẫn truy ngược được mã cũ, lịch, lượt và tổng khoản thu, không mở rộng quyền kết quả.
- [ ] Cập nhật hành chính lưu trước/sau, người xử lý và hiệu lực; dữ liệu đã chốt giữ nguyên trừ khi có quy trình điều chỉnh riêng.
- [ ] Ca hủy dịch vụ đã thu tiền giữ chỉ định và chứng từ gốc; phân biệt yêu cầu hủy, quyết định hủy, số được hoàn và số đã hoàn.
- [ ] Mỗi phân bổ viện phí chỉ rõ bên chịu, trạng thái dự kiến/xác nhận và số đã thu; tổng các phần khớp giá trị dịch vụ của chính ca đó.
- [ ] Ca điều chỉnh kết quả giữ quan hệ phiên bản và dấu vết; tiếp đón chỉ nhận trạng thái điều phối, không có nội dung qua ghi chú phụ.
- [ ] Quyền đại diện và quyền nhận dữ liệu không được suy ra từ người đi cùng hoặc bên trả tiền; cập nhật liên hệ không tự chuyển quyền tài khoản.
- [ ] Hành động tiếp theo sau thu hồi quyền bị chặn, không thay đổi ngầm dữ liệu và không sinh tệp ngoài quyền.
- [ ] Dấu vết có chủ thể, vai trò, tác vụ, đối tượng, thời điểm và kết quả; vai trò tiếp đón không sửa hoặc xóa dấu vết và không đọc toàn bộ lịch sử nhạy cảm.

## Ghi nhớ

Điểm cốt lõi là **đúng người, đúng đối tượng, đúng tác vụ và đúng thời điểm**. Tiếp đón cần đủ thông tin để vận hành trôi chảy, nhưng một lần xác minh, một quan hệ gia đình hay một khoản thanh toán không được biến thành quyền truy cập toàn bộ dữ liệu người bệnh.

## Tài liệu tham khảo

Các trang dưới đây là nguồn chính thức HL7, dùng bản FHIR R4 4.0.1 cố định để đối chiếu thuật ngữ và mô hình, không mặc định đây là bản mới nhất. Chúng không quyết định thay cơ sở bảng quyền Sao Mai, quy tắc đại diện, nghĩa vụ thanh toán hoặc chính sách áp dụng tại Việt Nam.

1. [HL7 FHIR R4 — Patient](https://hl7.org/fhir/R4/patient.html)
   Tra cứu phạm vi dữ liệu định danh, hành chính và quan hệ liên kết giữa các bản ghi người bệnh.
2. [HL7 FHIR R4 — Security](https://hl7.org/fhir/R4/security.html)
   Tra cứu sự tách biệt giữa xác thực, quyết định quyền và dấu vết; FHIR không tự cung cấp bảng phân quyền nghiệp vụ cho tiếp đón.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html)
   Tra cứu mô hình ghi sự kiện, chủ thể, đối tượng, thời điểm và kết quả để đối chiếu yêu cầu kiểm tra truy cập.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html)
   Tra cứu nguồn gốc tạo hoặc điều chỉnh một phiên bản dữ liệu, bổ trợ cho dấu vết truy cập chứ không thay thế nó.
