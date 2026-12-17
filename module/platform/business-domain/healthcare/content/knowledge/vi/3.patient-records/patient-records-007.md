# Đăng ký người bệnh chưa có giấy tờ và bổ sung định danh sau

> **Trọng tâm bài học:** Thiết kế luồng đăng ký khi thiếu giấy tờ và bổ sung định danh sau mà vẫn giữ đúng người, đúng hồ sơ và đúng liên kết giao dịch. **Nguyên tắc cốt lõi:** Bổ sung thông tin không tạo lại người bệnh; gợi ý trùng không thay thế quyết định gộp có căn cứ, và thay đổi định danh không tự quyết định quyền lợi, hoàn tiền hay nội dung kết quả.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả trong luồng đăng ký thiếu giấy tờ.
- Thiết kế dữ liệu tối thiểu, nguồn khai và trạng thái định danh mà không buộc nhập thông tin giả.
- Chọn đúng nhánh bổ sung, sửa sai hoặc rà soát gộp khi có bằng chứng mới và dữ liệu mâu thuẫn.
- Đặc tả quyền truy cập, phê duyệt, ánh xạ mã cũ và lưu vết cho thay đổi định danh.
- Kiểm chứng bằng dữ liệu giả lập các ảnh hưởng tới lịch trùng, dịch vụ đã thu, kết quả đã phát hành và phần chi phí từng bên chịu.

## Bài toán vận hành

Một người đến cơ sở y tế nhưng chưa xuất trình được giấy tờ định danh. Họ có thể nhớ rõ thông tin của mình, chỉ cung cấp được một phần, hoặc chưa thể cung cấp thông tin. Hệ thống vẫn cần tạo liên kết đáng tin cậy giữa người đang được tiếp nhận và các giao dịch phát sinh. Sau đó, khi có bằng chứng định danh, cơ sở phải bổ sung thông tin mà không làm mất lịch sử, gán nhầm kết quả, thu hai lần hay ghép hồ sơ của hai người khác nhau.

Bài học thuộc phạm vi phân tích nghiệp vụ y tế: tiếp nhận, hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả, cấp phát, thu chi và quyền lợi bảo hiểm. Không hướng dẫn chẩn đoán hoặc điều trị. Các tên, mã, ngày, số tiền và tình huống dưới đây đều là giả lập. Những quy tắc về xác minh, phê duyệt và thanh toán là **giả định vận hành để thiết kế hệ thống**, không phải quy định pháp luật hoặc chính sách bảo hiểm có thể áp dụng trực tiếp.

Mục tiêu không phải biến một hồ sơ “chưa có giấy tờ” thành hồ sơ “đã xác minh” càng nhanh càng tốt. Mục tiêu là duy trì đúng người, đúng liên kết giao dịch và đúng mức tin cậy trong suốt quá trình.

## 1. Chưa có giấy tờ không đồng nghĩa với chưa biết người bệnh

Cần phân biệt ít nhất ba trường hợp:

| Trường hợp | Điều cơ sở đã biết | Cách biểu diễn phù hợp |
|---|---|---|
| Có thông tin tự khai, chưa xuất trình giấy tờ | Người đến tự khai họ tên, ngày sinh hoặc thông tin liên hệ | Lưu dữ liệu tự khai và nguồn khai; trạng thái định danh chưa đối chiếu |
| Có hồ sơ cũ nhưng lần này chưa mang giấy tờ | Có một hoặc nhiều hồ sơ ứng viên | Thực hiện đối chiếu theo quy trình được duyệt; không mặc nhiên tạo mới hoặc nhận hồ sơ đầu tiên |
| Chưa thể cung cấp đủ thông tin | Chưa xác định chắc họ tên hoặc ngày sinh | Cấp mã nội bộ, dùng nhãn tạm rõ ràng; các trường chưa biết để trống có lý do |

“Chưa xuất trình giấy tờ” khác “không có giấy tờ”, “giấy tờ hết hiệu lực”, “giấy tờ không khớp” và “đang tranh chấp danh tính”. Nếu gộp tất cả thành một cờ `khong_co_giay_to`, nhân viên không biết việc tiếp theo là bổ sung, kiểm tra sai lệch hay chuyển người có thẩm quyền xử lý.

Một số người có thể cần người đại diện cung cấp thông tin. Khi đó phải lưu riêng người bệnh, người khai, quan hệ được khai và căn cứ xác nhận quyền đại diện theo chính sách cơ sở. Có người đi cùng hoặc cùng số điện thoại không tự động chứng minh quyền xem hồ sơ, nhận kết quả hay nhận tiền hoàn.

**Nguyên tắc giới hạn:** quá trình hoàn thiện định danh không được tự động trở thành điều kiện chặn mọi hoạt động tiếp nhận. Các tình huống cần xử lý ưu tiên phải đi theo quy trình chuyên môn đã được cơ sở phê duyệt; nhân viên hành chính không tự đưa ra quyết định chuyên môn trong chức năng đăng ký.

## 2. Những đối tượng không được đánh đồng

| Đối tượng | Ví dụ mã giả lập | Ý nghĩa trong bài |
|---|---|---|
| Hồ sơ người bệnh | `PAT-DEMO-071` | Đầu mối nhận diện và tập hợp lịch sử của một người; có thể đang chưa được đối chiếu giấy tờ |
| Lịch hẹn | `APT-DEMO-071` | Cam kết hoặc dự kiến về thời gian, dịch vụ, địa điểm; chưa chứng minh người đó đã đến khám |
| Lượt khám | `ENC-DEMO-201` | Lần tiếp nhận thực tế, có đơn vị phụ trách, thời điểm và trạng thái riêng |
| Chỉ định dịch vụ | `ORD-DEMO-451` | Yêu cầu thực hiện một dịch vụ trong lượt khám; có trạng thái thực hiện riêng |
| Kết quả | `RES-DEMO-451` | Đầu ra gắn với chỉ định; có phiên bản, người duyệt và lịch sử phát hành |
| Giao dịch tài chính | `PAY-DEMO-801` | Khoản thu, hoàn, điều chỉnh hoặc thanh toán; không phải hồ sơ người bệnh |
| Hồ sơ quyền lợi | `COV-DEMO-031` | Dữ liệu đề nghị và kết quả xác nhận bên chi trả theo phạm vi, thời gian và dịch vụ |

Mã nội bộ của hồ sơ người bệnh phải được cấp ngay cả khi thiếu giấy tờ. Không dùng số giấy tờ, số điện thoại hoặc họ tên làm khóa chính cho lịch sử khám. Việc bổ sung giấy tờ **không cấp lại mã hồ sơ chỉ vì danh tính đã được đối chiếu**.

Nếu phát hiện hồ sơ trùng, có thể cần chọn một hồ sơ đích và duy trì ánh xạ từ hồ sơ nguồn. Đây là nghiệp vụ gộp hồ sơ, khác với sửa thông tin trên một hồ sơ. Gộp hồ sơ không tự động gộp hai lượt khám, hai chỉ định hay hai hóa đơn.

```mermaid
flowchart TD
    PAT["Hồ sơ người bệnh PAT"] --> APT["Lịch hẹn APT"]
    PAT --> ENC["Lượt khám ENC"]
    PAT --> ID["Định danh và bằng chứng đối chiếu"]
    PAT --> COV["Quyền lợi theo phạm vi và thời gian"]
    APT -->|"có thể dẫn tới"| ENC
    ENC --> ORD["Chỉ định dịch vụ ORD"]
    ORD --> RES["Kết quả RES và từng phiên bản"]
    ENC --> FEE["Khoản tính phí"]
    PAYER["Người nộp tiền"] --> PAY["Khoản thu hoặc hoàn PAY"]
    PAY -->|"phân bổ hoặc đối chiếu"| FEE
```

Sơ đồ biểu diễn liên kết, không có nghĩa mọi lịch hẹn đều sinh lượt khám hoặc mọi chỉ định đều đã có kết quả. Khoản thu/hoàn `PAY` phân bổ vào khoản phải thu cụ thể. Người nộp tiền có thể khác người bệnh và khác bên chịu chi phí cuối cùng.

## 3. Hồ sơ tạm cần ít dữ liệu nhưng phải có nguồn gốc

### 3.1. Bộ dữ liệu phục vụ tiếp nhận

Giả định cơ sở cho phép lập hồ sơ với mã nội bộ và thông tin tối thiểu sẵn có. Những trường bắt buộc có thể khác giữa luồng tự khai và luồng chưa rõ danh tính; không bắt nhân viên nhập thông tin giả để vượt kiểm tra.

| Nhóm dữ liệu | Cách lưu đề xuất | Điểm cần kiểm soát |
|---|---|---|
| Mã hồ sơ nội bộ | Mã duy nhất do hệ thống cấp | Không tái sử dụng cho người khác, kể cả khi hồ sơ bị gộp |
| Tên | Tên tự khai hoặc nhãn tạm do hệ thống tạo | Phân biệt tên đã biết với nhãn tạm; không dùng cùng một tên “Vô danh” làm định danh |
| Ngày sinh | Ngày tự khai, giá trị chưa biết hoặc mức độ ước lượng nếu thực sự cần | Không tự điền ngày 01/01 để biến năm sinh ước lượng thành ngày sinh chính xác |
| Liên hệ | Thông tin được cung cấp, có trạng thái xác nhận riêng | Điện thoại của người nhà không đồng nghĩa điện thoại chính chủ |
| Người khai | Người bệnh, người đại diện hoặc nguồn tiếp nhận | Không ghi như thể người bệnh tự xác nhận khi thông tin do người khác khai |
| Lý do thiếu giấy tờ | Chưa mang, chưa có, chưa thể cung cấp, chờ đối chiếu hoặc lý do khác | Không dùng lý do này để suy đoán quyền lợi bảo hiểm |
| Trạng thái định danh | Chưa đủ thông tin, tự khai, đã đối chiếu, đang xử lý sai lệch | Hiển thị được mức tin cậy thay vì chỉ một dấu tích “đủ hồ sơ” |
| Dấu vết đăng ký | Người tạo, đơn vị, thời điểm, kênh tiếp nhận | Truy ra được nguồn của mỗi hồ sơ tạm |

Các thuộc tính bổ sung chỉ thu khi phục vụ quy trình cụ thể. Không thu thêm dữ liệu nhạy cảm chỉ vì biểu mẫu cũ có sẵn ô nhập.

### 3.2. Dữ liệu bổ sung khi đối chiếu

Thông tin giấy tờ cần có loại giấy tờ, thông tin nhận diện tương ứng, đơn vị hoặc quốc gia phát hành khi phù hợp, thời hạn nếu quy trình cần, trạng thái đối chiếu và người thực hiện. Mỗi thuộc tính cần cho biết nguồn nào đã xác nhận nó. Đối chiếu họ tên không tự chứng minh địa chỉ hiện tại hoặc số điện thoại là đúng.

Bằng chứng có thể là tham chiếu đến nơi lưu tài liệu được phân quyền. Không nhân bản ảnh giấy tờ vào mọi phiếu thu, chỉ định và kết quả. Quy tắc lưu bản chụp, thời hạn giữ và quyền tải xuống phải được chủ quy trình xác định trước khi triển khai.

Một số giấy tờ có thể được dùng trong nhiều quan hệ khác nhau. Ví dụ giấy tờ của người đại diện không được nhập vào trường giấy tờ cá nhân của người bệnh. Quy tắc phát hiện trùng theo giấy tờ phải xét loại giấy tờ, chủ thể và phạm vi phát hành, không chỉ so một chuỗi số.

## 4. Thiết kế trạng thái độc lập

Không nên dùng một trạng thái “hoàn tất hồ sơ” để điều khiển cả định danh, khám và viện phí.

### Trạng thái định danh

```text
CHƯA ĐỦ THÔNG TIN → TỰ KHAI → ĐÃ ĐỐI CHIẾU
         └──────────────────→ ĐANG XỬ LÝ SAI LỆCH
TỰ KHAI ────────────────────→ ĐANG XỬ LÝ SAI LỆCH
ĐÃ ĐỐI CHIẾU ────────────────→ ĐANG XỬ LÝ SAI LỆCH
ĐANG XỬ LÝ SAI LỆCH ────────→ trạng thái phù hợp sau quyết định có thẩm quyền
```

Mũi tên biểu diễn hành động được phép có điều kiện, không phải chuyển tự động. Trạng thái đã đối chiếu có thể cần xem xét lại khi phát hiện chứng cứ mâu thuẫn. Không xóa dấu vết của lần đối chiếu trước.

### Các trạng thái khác

- **Hồ sơ:** đang sử dụng, đang rà soát trùng, đã gộp thành bí danh của hồ sơ đích. Hồ sơ bị gộp không còn được tạo giao dịch mới độc lập.
- **Lượt khám:** được tiếp nhận, đang xử lý, hoàn tất hoặc hủy theo quy trình riêng. Thiếu giấy tờ không đồng nghĩa lượt khám bị hủy.
- **Quyền lợi:** chưa có dữ liệu, chờ kiểm tra, đã xác nhận phạm vi, không được chấp nhận hoặc đang đối chiếu. Đã đối chiếu danh tính không đồng nghĩa bảo hiểm đã chấp nhận chi trả.
- **Thanh toán:** chưa thu, tạm thu, đã phân bổ, chờ hoàn, đã hoàn hoặc cần đối chiếu. Không ghi “đã hoàn” chỉ vì đã duyệt đề nghị hoàn.

Ví dụ hợp lệ: hồ sơ đang `TỰ KHAI`, lượt khám đang xử lý, đã thu một khoản tạm nộp và quyền lợi đang chờ kiểm tra. Hệ thống phải biểu diễn được tổ hợp này mà không buộc nhân viên chọn một trạng thái sai.

## 5. Luồng nghiệp vụ từ đăng ký đến bổ sung định danh

### Bước 1. Tìm hồ sơ ứng viên trước khi tạo mới

Nhân viên tiếp nhận hỏi và tìm theo dữ liệu sẵn có trong phạm vi quyền được cấp. Kết quả tìm kiếm nên che bớt thông tin nhạy cảm, chỉ hiển thị phần cần để đối chiếu. Có thể chuẩn hóa khoảng trắng hoặc cách viết để gợi ý ứng viên nhưng không được coi đó là bằng chứng hai hồ sơ cùng người.

Nếu có ứng viên, thực hiện cách đối chiếu được cơ sở cho phép. Nếu chưa đủ căn cứ, giữ trạng thái chưa chắc chắn hoặc tạo hồ sơ tạm theo luồng riêng. Không chọn bừa hồ sơ trùng tên để giảm thời gian thao tác.

### Bước 2. Cấp mã nội bộ và xác nhận thông tin tiếp nhận

Hệ thống cấp mã `PAT`, ghi nhận nguồn khai và phần còn thiếu. Nhân viên xác nhận lại thông tin với người cung cấp nếu có thể. Nhãn, phiếu hẹn hoặc mã tra cứu dùng mã nội bộ và dấu hiệu nhận biết phù hợp; không in một số giấy tờ bịa ra.

Thông báo “chưa đối chiếu” phải xuất hiện tại nơi cần kiểm soát nhầm người, nhưng không làm lộ toàn bộ giấy tờ cho mọi vai trò. Thông tin chỉ mang tính hiển thị không thể thay thế khóa liên kết trong hệ thống.

### Bước 3. Tạo hoặc tiếp nhận đúng lượt khám

Lịch hẹn có thể được liên kết với hồ sơ tạm sau kiểm tra phù hợp, hoặc một lượt khám mới được tạo theo quy trình tiếp nhận. Ghi rõ hồ sơ mà lượt khám đang gắn vào và trạng thái định danh tại thời điểm tiếp nhận.

Tại các điểm chuyển giao, cơ sở áp dụng quy trình kiểm tra đúng người đã được phê duyệt. Khi thông tin thay đổi, cần thông báo cho các bộ phận có giao dịch đang mở, thay vì chỉ cập nhật ở quầy tiếp nhận rồi coi mọi màn hình đã đúng.

### Bước 4. Theo dõi nghĩa vụ bổ sung

Tạo một việc cần bổ sung gồm hồ sơ, thông tin còn thiếu, người phụ trách, kênh liên hệ được phép, mốc nhắc và lý do đang chờ. Đây là việc hành chính, không phải một chỉ định dịch vụ mới.

Mốc bổ sung là tham số chính sách. Không tự khẳng định một thời hạn pháp lý hoặc mặc định hết thời hạn thì mất quyền lợi. Nếu người bệnh chưa bổ sung được, chuyển xử lý ngoại lệ phù hợp và giữ lịch sử liên hệ.

### Bước 5. Nhận và đối chiếu bằng chứng

Người thực hiện kiểm tra thẩm quyền thao tác, chủ thể của tài liệu, dữ liệu liên quan và hồ sơ ứng viên. Có ba nhánh quyết định:

1. **Cùng người, chưa thấy hồ sơ trùng:** bổ sung thông tin trên hồ sơ hiện tại; giữ mã `PAT`.
2. **Có hồ sơ khác có khả năng cùng người:** chuyển rà soát trùng; chưa gộp tự động.
3. **Có sai lệch chưa giải thích được:** mở vụ việc đối chiếu, lưu bằng chứng và khóa đúng thao tác rủi ro theo chính sách; không đổi toàn bộ hồ sơ chỉ theo lời yêu cầu mới.

### Bước 6. Đánh giá ảnh hưởng và hoàn tất

Trước khi xác nhận thay đổi, hiển thị các đối tượng liên quan: lịch hẹn tương lai, lượt khám đang mở, chỉ định đang làm, kết quả đã phát hành, thuốc đã cấp phát, khoản thu/hoàn và hồ sơ bảo hiểm đã gửi. Không cần mở toàn bộ nội dung chuyên môn để biết một kết quả đã được phát hành.

Mỗi đối tượng có cách xử lý khác nhau. Việc bổ sung giấy tờ có thể hoàn tất trước khi đối chiếu tài chính xong; cần ghi rõ phần nào đã xong, phần nào đang chờ và ai chịu trách nhiệm.

## 6. Bổ sung, sửa sai và gộp hồ sơ là ba nghiệp vụ khác nhau

| Nghiệp vụ | Khi nào dùng | Điều không được làm |
|---|---|---|
| Bổ sung định danh | Hồ sơ thiếu thông tin, bằng chứng mới phù hợp | Tạo lại người bệnh hoặc thay khóa liên kết lịch sử |
| Sửa sai thuộc tính | Có căn cứ cho thấy một dữ liệu đã ghi sai | Xóa giá trị cũ, sửa âm thầm phiếu đã phát hành |
| Gộp hồ sơ trùng | Hai hồ sơ được phê duyệt là cùng một người | Gộp theo tên giống nhau; gộp hóa đơn, lượt khám hoặc kết quả như thể là cùng giao dịch |

### Kiểm soát khi gộp

- Lập danh sách hồ sơ nguồn và hồ sơ đích, căn cứ kết luận, người đề nghị và người phê duyệt theo mô hình phân quyền giả định của cơ sở.
- So sánh các điểm mâu thuẫn trước khi gộp. Không chọn giá trị “mới nhất” làm đúng cho mọi trường.
- Duy trì mã cũ như bí danh có kiểm soát. Tra cứu mã cũ phải dẫn tới hồ sơ đích mà vẫn thể hiện nguồn lịch sử khi người dùng có quyền.
- Giữ nguyên mã lịch hẹn, lượt khám, chỉ định, mẫu, kết quả và giao dịch tài chính. Thay đổi liên kết hoặc ánh xạ phải có nhật ký; không tạo bản sao giao dịch để “chuyển bệnh nhân”.
- Không tự hợp nhất quyền truy cập, sự đồng ý, người đại diện hoặc quyền lợi bảo hiểm của hai hồ sơ. Các quyền này có thể chỉ hiệu lực cho một thời kỳ hoặc một lượt khám.
- Tạm ngăn tạo mới trên hồ sơ nguồn đã gộp. Giao dịch đang xử lý phải nhận được trạng thái mới, tránh tiếp tục ghi vào một hồ sơ đã đóng.
- Có phương án xử lý gộp nhầm: phê duyệt tách lại liên kết theo nguồn gốc, xác định giao dịch phát sinh sau gộp và rà soát nơi đã nhận dữ liệu. Không coi một nút “hoàn tác” là đủ.

**Không nhầm gộp trùng với chuyển nhầm dịch vụ:** nếu chỉ một chỉ định đã bị gán sai người, gộp toàn bộ hai hồ sơ là cách sửa sai nguy hiểm. Cần một quy trình xử lý sự cố liên kết ở phạm vi giao dịch, có thẩm quyền và kiểm tra ảnh hưởng riêng.

## 7. Phân quyền và lưu vết

Ma trận dưới đây là mô hình giả lập để thảo luận với cơ sở, không phải sự phân công bắt buộc cho mọi nơi.

| Vai trò | Được thực hiện | Giới hạn quan trọng |
|---|---|---|
| Tiếp nhận | Tạo hồ sơ tạm, ghi tự khai, tiếp nhận tài liệu bổ sung | Không tự duyệt gộp hoặc sửa nội dung kết quả |
| Người được phân công đối chiếu | Đối chiếu bằng chứng, xác nhận trường dữ liệu trong phạm vi quyền | Không dùng quyền xác minh để xem mọi bệnh án không liên quan |
| Quản trị chất lượng dữ liệu hồ sơ | Rà soát trùng, lập phương án gộp, xử lý sai lệch | Gộp cần phê duyệt độc lập trong giả định bài học; không tự đổi nghĩa vụ tài chính |
| Nhân sự chuyên môn được phân công | Nhận biết trạng thái định danh, xác nhận ảnh hưởng trong lượt khám | Không mặc nhiên có quyền sửa giấy tờ hoặc gộp hồ sơ |
| Bộ phận thực hiện dịch vụ, cấp phát | Xem dữ liệu cần để đối chiếu đúng người và thực hiện nhiệm vụ được phân công | Không truy cập ảnh giấy tờ nếu không có nhu cầu được cấp quyền |
| Thu ngân, đối chiếu viện phí | Xem liên kết khoản thu, thực hiện hoàn/điều chỉnh được duyệt | Không xác nhận danh tính bằng cách đổi tên trên phiếu thu; không tự sửa quyền lợi |
| Bộ phận bảo hiểm | Kiểm tra quyền lợi, lập và đối chiếu hồ sơ yêu cầu chi trả | Không coi mọi khoản đã thu là phần người bệnh phải chịu cuối cùng |
| Kiểm tra tuân thủ được ủy quyền | Đọc nhật ký phục vụ vụ việc trong phạm vi được giao | Không xuất hàng loạt hồ sơ chỉ vì có quyền đọc nhật ký |

Quyền cần kết hợp vai trò, đơn vị, quan hệ với lượt khám và mục đích truy cập. Quyền sửa thông tin hành chính khác quyền duyệt thay đổi; quyền xem màn hình khác quyền tải tài liệu hoặc xuất dữ liệu.

### Nhật ký tối thiểu cho thay đổi định danh

Một sự kiện cần ghi: mã sự kiện, mã hồ sơ, thuộc tính thay đổi, giá trị trước và sau, nguồn dữ liệu, tham chiếu bằng chứng, lý do, người thao tác, người phê duyệt khi cần, thời điểm và kết quả thao tác. Với gộp hồ sơ cần thêm hồ sơ nguồn, hồ sơ đích và danh sách liên kết bị ảnh hưởng.

Không cho người sửa dữ liệu nghiệp vụ tự xóa nhật ký tương ứng. Nhật ký cũng chứa thông tin nhạy cảm nên phải có quyền đọc và quy tắc giữ riêng. Thông báo cho bộ phận liên quan chỉ mang dữ liệu cần thiết, không đính kèm giấy tờ đầy đủ trong mọi thông báo.

Nếu hai nhân viên cùng mở một hồ sơ, người lưu sau phải thấy dữ liệu đã thay đổi hoặc được yêu cầu xem lại. Không cho bản nhập cũ ghi đè quyết định đối chiếu vừa được duyệt. Yêu cầu tạo hồ sơ gửi lại do lỗi mạng cần có cơ chế nhận diện cùng một yêu cầu để không cấp thêm hồ sơ chỉ vì bấm lại; cơ chế này không thay thế rà soát hai lần đăng ký độc lập.

## 8. Sản phẩm mẫu: từ hồ sơ tự khai đến đối chiếu hoàn tất

### Dữ kiện ban đầu

Tại cơ sở giả lập An Hòa, một người tự khai là **Nguyễn Minh An**, sinh ngày **09/10/1992**, chưa mang giấy tờ. Các mã dưới đây không đại diện cho người thật.

- Nhân viên lập `PAT-DEMO-071`, trạng thái `TỰ KHAI`, sau khi chưa đủ căn cứ chọn hồ sơ cũ.
- Lượt khám là `ENC-DEMO-201`.
- Dịch vụ `ORD-DEMO-451` đã thực hiện, phí 300.000 đồng; kết quả `RES-DEMO-451` đã phát hành.
- Dịch vụ `ORD-DEMO-452` phí 450.000 đồng, chưa thực hiện.
- Có khoản thu `PAY-DEMO-801` là 750.000 đồng, được phân bổ 300.000 đồng cho `ORD-DEMO-451` và 450.000 đồng cho `ORD-DEMO-452`.
- Quyền lợi bảo hiểm đang chờ kiểm tra, chưa kết luận bên nào chịu chi phí cuối cùng.

Ở đây đã có khoản thu thực tế nhưng chưa được suy ra toàn bộ 750.000 đồng là trách nhiệm cuối cùng của người bệnh. Người nộp tiền được ghi riêng trong giao dịch, cùng căn cứ nhận hoàn theo quy trình cơ sở.

### Nhận giấy tờ và tìm thấy hai ứng viên

Sau đó, người bệnh bổ sung tài liệu giả lập `DOC-DEMO-023`, mang tham chiếu định danh `GIAY-TO-GIA-LAP-071`. Đây chỉ là chuỗi phục vụ bài tập, không phải số giấy tờ có giá trị sử dụng.

| Hồ sơ ứng viên | Dữ liệu hiện có | Quyết định trước đối chiếu |
|---|---|---|
| `PAT-DEMO-018` | Cùng tên và ngày sinh, có tham chiếu định danh phù hợp với tài liệu mới | Ứng viên cần rà soát; chưa tự động gộp |
| `PAT-DEMO-009` | Cùng tên, sinh 21/06/1988, dùng thông tin liên hệ của cùng hộ gia đình | Không đủ căn cứ cùng người; phải giữ tách biệt |

Giả định người có thẩm quyền đã hoàn tất đối chiếu bằng chứng và giải thích được các dữ liệu liên quan, xác nhận `071` và `018` là cùng người. Phương án được duyệt chọn `PAT-DEMO-018` làm hồ sơ đích; `PAT-DEMO-071` trở thành bí danh nguồn. Không gộp `PAT-DEMO-009`.

Sau gộp, `ENC-DEMO-201`, `ORD-DEMO-451`, `ORD-DEMO-452`, `RES-DEMO-451` và `PAY-DEMO-801` vẫn giữ mã riêng. Hệ thống chỉ điều chỉnh liên kết định danh có lưu vết. Một lượt khám cũ khác của `PAT-DEMO-018` vẫn là lượt khám riêng, không bị nhập vào `ENC-DEMO-201`.

### Lịch hẹn có thể trùng sau khi nhận ra cùng người

Giả định hai hồ sơ nguồn và đích đang có hai lịch hẹn cùng người, cùng tài nguyên, cùng khung giờ ngày 12/03/2030. Sau gộp, bộ phận đặt lịch phải nhận cảnh báo và xử lý theo quy tắc tài nguyên của cơ sở. Chưa có quyết định thì không tự xóa một lịch hẹn, không hủy lượt khám đã tiếp nhận và không tạo hoàn tiền ngầm.

Ca này kiểm chứng rằng nhận diện trùng người không giải quyết thay nghiệp vụ đặt trùng lịch. Hệ thống cũng cần kiểm tra lịch trùng khi người dùng tiếp tục tạo lịch trên mã cũ đã trở thành bí danh.

### Hủy dịch vụ đã thu tiền

Giả định yêu cầu hủy `ORD-DEMO-452` được duyệt vì dịch vụ chưa thực hiện và chính sách giả lập cho phép hoàn đủ phần đã thu. Nhân viên cần kiểm tra đồng thời trạng thái thực hiện, phần thu đã phân bổ và yêu cầu hoàn có tồn tại hay chưa.

| Bước | Phí dịch vụ còn hiệu lực | Tổng đã thu từ người nộp | Tổng đã hoàn thực tế | Tiền còn giữ từ người nộp |
|---|---:|---:|---:|---:|
| Trước hủy | 750.000 | 750.000 | 0 | 750.000 |
| Đã hủy phí 450.000, chưa chi hoàn | 300.000 | 750.000 | 0 | 750.000 |
| Đã thực hiện hoàn 450.000 | 300.000 | 750.000 | 450.000 | 300.000 |

Đơn vị trong bảng là đồng. Ở dòng giữa, 450.000 đồng là khoản chờ hoàn, không phải doanh thu của dịch vụ còn hiệu lực. Trạng thái “hủy chỉ định” và trạng thái “đã hoàn tiền” khác nhau. Không xóa phiếu thu gốc; ghi giao dịch hoàn và liên kết tới phần phân bổ bị hủy. Thao tác gửi lại không được tạo hai khoản hoàn cho cùng một đề nghị đã xử lý.

Nếu dịch vụ đã thực hiện một phần hoặc có khoản không được hoàn theo thỏa thuận, phải đi nhánh khác được cơ sở duyệt. Không lấy kết quả của ví dụ hoàn đủ áp dụng cho mọi hủy dịch vụ.

### Xác định phần từng bên chịu

Giả định đối chiếu sau đó xác nhận: trên 300.000 đồng dịch vụ còn hiệu lực, bên bảo hiểm chấp nhận chịu 210.000 đồng và người bệnh chịu 90.000 đồng. Đây là kết quả được cung cấp trong tình huống, **không phải tỷ lệ bảo hiểm mặc định**.

| Nội dung | Người bệnh | Bên bảo hiểm | Tổng |
|---|---:|---:|---:|
| Trách nhiệm cuối cùng đã được xác nhận | 90.000 | 210.000 | 300.000 |

Cần phân biệt trách nhiệm với dòng tiền. Ngay sau hoàn dịch vụ 450.000 đồng, cơ sở còn giữ 300.000 đồng từ người nộp, dù phần người bệnh chịu cuối cùng chỉ là 90.000 đồng. Theo giả định riêng của ca này, chỉ khi bên bảo hiểm đã thanh toán thực tế 210.000 đồng, đối chiếu không còn khoản cấn trừ và đề nghị hoàn được duyệt thì cơ sở mới hoàn thêm 210.000 đồng cho đúng người có quyền nhận.

Sau hai lần hoàn, tổng hoàn là 660.000 đồng; tiền còn giữ từ người nộp là `750.000 − 660.000 = 90.000 đồng`. Cộng khoản bảo hiểm đã thanh toán `210.000 đồng`, tổng thu ròng cho dịch vụ là `300.000 đồng`.

Nếu quyền lợi chưa được chấp nhận hoặc chưa thanh toán, phải thể hiện khoản đang chờ và cơ chế xử lý theo thỏa thuận áp dụng. Không tự chuyển phần chưa được bên bảo hiểm thanh toán thành nợ người bệnh. Nếu hồ sơ yêu cầu chi trả đã gửi bằng mã cũ, cần cập nhật hoặc đối chiếu tham chiếu theo giao diện được duyệt, tránh gửi thêm một yêu cầu chi trả độc lập cho cùng dịch vụ.

### Kết quả đã phát hành không bị sửa âm thầm

`RES-DEMO-451` đã phát hành khi hồ sơ còn mã `PAT-DEMO-071`. Sau đối chiếu, nội dung chuyên môn không vì thế mà tự thay đổi. Cần tách:

- **Cập nhật liên kết hồ sơ:** kết quả được truy cập qua hồ sơ đích và có thể tra theo mã nguồn có quyền.
- **Sửa thông tin định danh trên bản phát hành:** nếu quy trình yêu cầu phát hành bản điều chỉnh, lưu phiên bản mới, lý do, người duyệt và quan hệ thay thế; vẫn giữ phiên bản đã phát hành trước đó cùng trạng thái phù hợp.
- **Điều chỉnh nội dung chuyên môn:** chỉ theo quy trình và thẩm quyền chuyên môn riêng; không thuộc quyền sửa hành chính.

Ví dụ nhật ký không chứa nội dung chẩn đoán:

```text
Sự kiện: EVT-DEMO-945
Đối tượng: RES-DEMO-451
Loại: điều chỉnh định danh trên bản phát hành
Phiên bản trước: v1, liên kết nguồn PAT-DEMO-071
Phiên bản sau: v2, liên kết đích PAT-DEMO-018
Lý do: hoàn tất đối chiếu và gộp hồ sơ theo MERGE-DEMO-014
Nội dung chuyên môn: không thay đổi
Người đề nghị / người duyệt / thời điểm: lưu theo tài khoản và sự kiện thực tế
Phân phối lại: theo danh sách người nhận được phép, có trạng thái gửi và xác nhận
```

Nếu nghi ngờ kết quả thuộc người khác, dừng nhánh sửa định danh thông thường và chuyển xử lý sự cố liên kết theo quy trình cơ sở. Không “sửa tên cho khớp” để hợp thức hóa một liên kết chưa được xác nhận. Với thuốc đã cấp phát hoặc dịch vụ đang thực hiện, cần báo đúng bộ phận đánh giá ảnh hưởng; không tự tạo chỉ định hoặc cấp phát lại do thay mã hồ sơ.

### Đầu ra hoàn chỉnh: bộ tiêu chí nghiệm thu của ca An Hòa

Bảng sau là sản phẩm đặc tả đã điền cho đúng dữ kiện của ca, dùng để kiểm tra từ đăng ký đến đối chiếu sau cùng. Các điều kiện phê duyệt là giả định của bài, không phải chính sách có thể áp dụng cho mọi cơ sở.

| Mã | Given — Điều kiện có sẵn | When — Hành động | Then — Kết quả phải quan sát |
|---|---|---|---|
| AC-01 | Chưa đủ căn cứ chọn hồ sơ cũ; người bệnh khai tên và ngày sinh như trên | Tiếp nhận đăng ký | Tạo `PAT-DEMO-071` ở trạng thái `TỰ KHAI`, ghi nguồn; liên kết `ENC-DEMO-201` mà không bịa số giấy tờ |
| AC-02 | `DOC-DEMO-023` đã được đối chiếu; phương án `MERGE-DEMO-014` được duyệt cho `071` và `018` | Người có quyền xác nhận gộp | `018` là đích, `071` là bí danh; `009` vẫn tách biệt; các mã `ENC`, `ORD`, `RES`, `PAY` nêu trong ca không đổi, có báo cáo liên kết bị ảnh hưởng |
| AC-03 | Hai lịch hẹn cùng tài nguyên, cùng khung giờ ngày 12/03/2030 trở thành cùng người | Kiểm tra lịch sau gộp hoặc tạo lịch qua mã cũ | Cảnh báo tới bộ phận đặt lịch; chưa có quyết định thì giữ hai lịch, không tự hủy lượt khám hay sinh hoàn tiền |
| AC-04 | `ORD-DEMO-452` chưa thực hiện, có phân bổ thu 450.000 đồng và được duyệt hủy/hoàn đủ | Hủy dịch vụ rồi chi hoàn thành công | Phí còn hiệu lực 300.000 đồng; `PAY-DEMO-801` giữ nguyên; thêm giao dịch hoàn liên kết phân bổ 450.000 đồng; tiền giữ từ người nộp còn 300.000 đồng; gửi lại cùng yêu cầu không hoàn thêm |
| AC-05 | Trách nhiệm đã xác nhận là người bệnh 90.000 đồng, bảo hiểm 210.000 đồng | Bảo hiểm thực trả 210.000 đồng, đối chiếu xong và đề nghị hoàn tiếp được duyệt | Hoàn tiếp 210.000 đồng cho đúng người có quyền nhận; tổng hoàn 660.000 đồng; giữ từ người nộp 90.000 đồng; cộng tiền bảo hiểm, thu ròng bằng 300.000 đồng |
| AC-06 | Chỉ định danh trên bản phát hành cần điều chỉnh và đã có phê duyệt | Phát hành v2 của `RES-DEMO-451` | Giữ v1, ghi quan hệ điều chỉnh v1–v2 và `EVT-DEMO-945`, lý do, tài khoản, thời điểm; nội dung chuyên môn không đổi; phân phối lại đúng người nhận được phép |
| AC-07 | Tài khoản thu ngân chỉ có quyền thu/hoàn theo phân công | Thử gộp hồ sơ hoặc tải ảnh giấy tờ | Từ chối thao tác ngoài quyền và ghi sự kiện theo chính sách; vẫn cho đối chiếu khoản hoàn cần thiết trong phạm vi được cấp |

**Vì sao chọn thiết kế này?**

1. **Giữ mã giao dịch, thay liên kết có kiểm soát:** giúp truy ra giao dịch trước và sau gộp, đồng thời không biến hai lượt khám thật thành một hoặc nhân đôi khoản thu.
2. **Tách quyết định theo đối tượng:** bộ phận hồ sơ quyết định gộp không tự thay quyết định đặt lịch, hoàn tiền, quyền lợi hay điều chỉnh bản kết quả. Mỗi việc có trạng thái và người chịu trách nhiệm riêng.
3. **Tách trách nhiệm chi trả khỏi tiền đang giữ:** 300.000 đồng phí còn hiệu lực không chứng minh người bệnh chịu cả 300.000 đồng; bảng đối chiếu phải phản ánh cả khoản bảo hiểm đã chấp nhận và đã thực trả.
4. **Giữ phiên bản và giới hạn quyền:** người xử lý định danh có thể kiểm tra trạng thái phát hành mà không cần đọc toàn bộ nội dung kết quả; bản cũ vẫn giải thích được sau khi có bản điều chỉnh.

**Nhánh ngoại lệ cần giữ mở:** nếu đối chiếu `071`–`018` chưa giải quyết được mâu thuẫn, AC-02 chưa được chạy; lưu vụ việc chờ xử lý, không chuyển lịch sử sang hồ sơ ứng viên. Nếu dịch vụ `452` đã được thực hiện một phần, không dùng AC-04 hoàn đủ; chuyển người có thẩm quyền xem chính sách áp dụng, đồng thời giữ nguyên phiếu thu và trạng thái chờ quyết định.

## 9. Quy tắc nghiệp vụ cần đặc tả rõ

| Mã | Quy tắc trong mô hình giả lập | Hệ quả cần quan sát |
|---|---|---|
| ID-01 | Hồ sơ thiếu giấy tờ vẫn có mã nội bộ duy nhất | Mọi giao dịch có đầu mối liên kết; không dùng số giấy tờ giả |
| ID-02 | Thông tin chưa biết không được thay bằng dữ liệu đoán có vẻ chính xác | Tra cứu và đối chiếu không hiểu nhầm dữ liệu ước lượng thành dữ liệu đã xác nhận |
| ID-03 | Bổ sung giấy tờ không tự tạo người bệnh mới | Lịch sử trước và sau bổ sung cùng truy vết được |
| ID-04 | Gợi ý trùng không phải quyết định gộp | Tên, ngày sinh hoặc số liên hệ giống nhau chỉ tạo ứng viên |
| ID-05 | Gộp cần căn cứ và phê duyệt theo phạm vi quyền | Có sự kiện gộp, ánh xạ nguồn-đích và báo cáo ảnh hưởng |
| ID-06 | Không gộp các giao dịch chỉ vì gộp hồ sơ | Hai lượt khám thật vẫn tồn tại riêng; không mất phí hoặc kết quả |
| ID-07 | Quyền lợi và định danh được xét độc lập | Đã xác minh giấy tờ không bật tự động trạng thái bảo hiểm chấp nhận |
| ID-08 | Hủy dịch vụ đã thu phải đối chiếu thực hiện và phân bổ thu | Hủy, điều chỉnh phí, đề nghị hoàn và chi hoàn có trạng thái riêng |
| ID-09 | Kết quả đã phát hành thay đổi phải có lưu vết phù hợp | Không ghi đè bản phát hành cũ hoặc coi đổi định danh là đổi nội dung chuyên môn |
| ID-10 | Mã nguồn đã gộp không nhận giao dịch mới độc lập | Quét mã cũ được định tuyến có kiểm soát; thao tác mở trước gộp phải kiểm tra lại |
| ID-11 | Người xem và người sửa chỉ thấy dữ liệu cần cho nhiệm vụ | Thu ngân không được tải giấy tờ chỉ vì đang hoàn tiền |
| ID-12 | Thao tác lặp không tạo thêm thu, hoàn hoặc giao dịch trùng | Có thể giải thích trạng thái thành công khi người dùng gửi lại sau mất kết nối |

Khi làm rõ yêu cầu với cơ sở, mỗi quy tắc cần được xác nhận chủ sở hữu, điều kiện ngoại lệ và người có quyền quyết định. Không trình bày các giả định trên như chính sách đã được cơ sở thực tế phê duyệt.

## 10. Kiểm chứng bằng dữ liệu giả lập

Các ca sau dùng môi trường học tập, không dùng hồ sơ hay giấy tờ thật. Chuẩn bị vai trò thử nghiệm tách biệt để kiểm tra cả thao tác được phép và bị từ chối.

| Ca kiểm thử | Thao tác hoặc dữ kiện | Kết quả mong đợi |
|---|---|---|
| T01: đăng ký thiếu giấy tờ | Có tên tự khai, chưa có ngày sinh chắc chắn | Tạo mã nội bộ; không bắt nhập ngày sinh hoặc giấy tờ giả; lưu nguồn và phần thiếu |
| T02: chưa rõ danh tính | Chưa cung cấp được tên và ngày sinh | Dùng nhãn tạm riêng; không trùng khóa với người chưa rõ danh tính khác |
| T03: bổ sung không trùng | Tài liệu phù hợp hồ sơ hiện tại, không có ứng viên khác | Cập nhật trên cùng mã hồ sơ, lưu trước-sau và bằng chứng |
| T04: cùng tên khác người | Hai hồ sơ cùng tên, khác căn cứ định danh | Không tự gộp; không làm lộ kết quả của người còn lại |
| T05: cùng liên hệ | Nhiều người dùng một liên hệ hộ gia đình | Không coi liên hệ là khóa duy nhất của người bệnh |
| T06: ngày sinh lệch | Ngày tự khai và giấy tờ lệch một ngày, chưa có kết luận | Mở xử lý sai lệch; không thay âm thầm hoặc tự gộp |
| T07: hồ sơ trùng được duyệt | Gộp `071` vào `018`, còn lượt khám và khoản thu đang mở | Các mã giao dịch giữ nguyên, mã nguồn tra được có kiểm soát, không nhân đôi công nợ |
| T08: đặt trùng sau gộp | Hai lịch hẹn cùng tài nguyên, cùng thời gian | Cảnh báo và chuyển xử lý lịch; không xóa lịch hoặc hoàn tiền tự động |
| T09: hủy đã thu | Dịch vụ 450.000 đồng chưa thực hiện, đã thu đủ | Sau hủy phí có đề nghị hoàn 450.000 đồng; chỉ khi chi hoàn thành công mới ghi đã hoàn |
| T10: hủy sau thực hiện | Dịch vụ đã có trạng thái thực hiện | Không đi nhánh hoàn đủ của T09; yêu cầu xử lý theo chính sách tương ứng |
| T11: điều chỉnh bản kết quả | Kết quả đã phát hành, chỉ đổi định danh đã duyệt | Giữ phiên bản trước, có bản điều chỉnh nếu cần, lý do và người duyệt; không đổi nội dung chuyên môn |
| T12: quyền không phù hợp | Tài khoản thu ngân thử gộp hoặc tải ảnh giấy tờ | Bị từ chối; không lộ dữ liệu ngoài phạm vi; ghi nhận truy cập theo chính sách |
| T13: cập nhật đồng thời | Hai người sửa hồ sơ; người thứ nhất vừa duyệt đối chiếu | Người thứ hai được yêu cầu xem lại, không ghi đè bằng bản cũ |
| T14: gửi lại sau lỗi mạng | Gửi lại cùng yêu cầu hoàn đã thành công | Trả kết quả của yêu cầu cũ; không tạo lần hoàn thứ hai |
| T15: mã cũ sau gộp | Quét mã nguồn tại điểm cấp phát hoặc nhận kết quả | Tra được liên kết đúng theo quyền, không tạo hồ sơ hoặc giao dịch độc lập ở mã nguồn |
| T16: sửa gộp nhầm | Có quyết định tách lại và giao dịch phát sinh sau gộp | Phân loại lại theo nguồn gốc có phê duyệt, rà soát nơi nhận dữ liệu; không xóa dấu vết gộp cũ |

Không chỉ kiểm tra màn hình hiển thị đúng tên. Phải kiểm tra bản in, kết quả đã phát hành, danh sách chờ của các bộ phận, tra cứu mã cũ và đối chiếu tiền có cùng phản ánh quyết định hay còn dữ liệu lệch.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Bắt nhập số giấy tờ ở mọi luồng, dùng cùng số giả để qua màn hình | Không có luồng thiếu thông tin; dữ liệu giả làm sai tìm trùng và dữ liệu gửi đối tác | Cho phép trạng thái chưa đối chiếu, lưu lý do thiếu. Sai: nhập `000000` như giấy tờ thật → Đúng: chưa có giá trị, mã nội bộ riêng và việc cần bổ sung |
| Cấp mã hồ sơ mới ngay khi nhận giấy tờ | Nhầm định danh bên ngoài với khóa liên kết; phiếu thu, lịch hẹn, mã mẫu hoặc cấp phát bị đứt lịch sử | Bổ sung trên mã nội bộ hiện tại; chỉ mở quy trình gộp khi phát hiện hồ sơ trùng. Sai: tạo PAT khác sau đối chiếu → Đúng: giữ PAT và lưu thay đổi thuộc tính |
| Tự gộp khi tên hoặc số điện thoại giống nhau | Liên hệ hộ gia đình và tên không duy nhất; có thể chuyển kết quả sang người khác | Chỉ đưa vào danh sách ứng viên, giải quyết sai lệch và phê duyệt có căn cứ. Sai: cùng liên hệ là cùng người → Đúng: cùng liên hệ chỉ là tín hiệu rà soát |
| In lại bản kết quả cũ với định danh hiện tại, không lưu phiên bản | Không biết bản nào từng gửi đi, ai sửa và sửa vì sao | Giữ bản đã phát hành; nếu phải điều chỉnh thì có phiên bản mới, quan hệ thay thế, lý do, người duyệt và danh sách phân phối. Không sửa nội dung chuyên môn bằng quyền hành chính |
| Coi mọi khoản đã thu là phần người bệnh chịu | Nhầm dòng tiền với trách nhiệm; báo sai công nợ hoặc hoàn thiếu | Đối chiếu riêng phí còn hiệu lực, người nộp, khoản bảo hiểm chấp nhận/thực trả và phần từng bên chịu. Sai: thu 750.000 thì người bệnh chịu 750.000 → Đúng: tính theo dịch vụ và kết quả xác nhận trong từng ca |
| Gắn nhãn “đã hoàn” ngay khi hủy chỉ định | Trạng thái hủy bị dùng thay cho chi tiền; nhân viên thông báo hoàn dù người nộp chưa nhận | Tách hủy, điều chỉnh phí, duyệt hoàn và chi hoàn. Sai: hủy dịch vụ là xóa phiếu thu → Đúng: giữ phiếu thu, lập giao dịch hoàn liên kết, chỉ ghi đã hoàn sau khi chi thành công |
| Xem gộp hồ sơ là kết thúc toàn bộ vụ việc | Bỏ sót lịch hẹn trùng, yêu cầu chi trả cũ, kết quả đã gửi hoặc quyền đại diện | Lập danh sách ảnh hưởng, người phụ trách và trạng thái từng việc. Sai: tự cộng toàn bộ quyền từ hai hồ sơ → Đúng: rà soát quyền theo phạm vi, thời kỳ và lượt khám trước khi áp dụng |

## Bài thực hành

Bốn bài dưới đây độc lập với nhau và với ca An Hòa. Không cộng tiền hoặc dùng quyết định gộp của bài này làm căn cứ cho bài khác; tất cả mã và dữ liệu đều giả lập.

### Bài 1. Lập hồ sơ tự khai không bịa dữ liệu

**Đầu vào:** Trần Mai Anh tự khai họ tên, chưa cung cấp được ngày sinh và chưa mang giấy tờ. Tìm kiếm trong phạm vi quyền chưa có hồ sơ ứng viên phù hợp. Hệ thống cấp `PAT-T-001`; có lịch hẹn `APT-T-001` đang chờ tiếp nhận, chưa có lượt khám. Chính sách học tập cho phép tiếp nhận thông tin tự khai và để trống trường chưa biết.

**Đầu ra cần nộp:** một bản ghi gồm mã hồ sơ, tên, ngày sinh, nguồn khai, lý do thiếu giấy tờ, trạng thái định danh và việc cần bổ sung có người phụ trách. Nêu hai dữ liệu không được tự điền; xác định trước và sau khi tiếp nhận lịch hẹn, đối tượng nào giữ mã riêng.

### Bài 2. Phát hiện lịch trùng qua mã bí danh

**Đầu vào:** Đã có quyết định hợp lệ gộp `PAT-C-020` vào `PAT-C-010`. Hai lịch `APT-C-01` và `APT-C-02` cùng tài nguyên `ROOM-DEMO-C`, từ 09:00 đến 09:30 ngày 20/04/2030, đang ở trạng thái xác nhận và đều chưa tiếp nhận. Theo quy tắc giả lập, tài nguyên chỉ nhận một lịch tại một thời điểm. Nhân viên sau đó quét mã cũ `PAT-C-020` để đặt thêm cùng khung giờ; chưa có ai được duyệt hủy hay đổi lịch cũ.

**Đầu ra cần nộp:** bảng ba dòng cho: kiểm tra sau gộp, tạo lịch qua mã cũ và yêu cầu hủy một lịch chưa được duyệt. Mỗi dòng ghi cách tìm hồ sơ đích, xung đột phải phát hiện, hành động được phép và hành động không được tự làm. Nêu có được tạo lượt khám hoặc hoàn tiền chỉ từ việc phát hiện trùng hay không.

### Bài 3. Xử lý sai lệch, dịch vụ đã thu và quyền thao tác

#### Dữ kiện

Cơ sở giả lập Bình Minh có dữ liệu:

- `PAT-B-301`: tên tự khai Lê Gia Hòa, ngày sinh chưa biết, định danh `TỰ KHAI`.
- `PAT-B-114`: cũng tên Lê Gia Hòa, ngày sinh 05/05/1985, đã đối chiếu. Hai hồ sơ có cùng mã liên hệ hộ gia đình `CONTACT-DEMO-B`.
- Lượt khám `ENC-B-41` thuộc `PAT-B-301`, có dịch vụ `ORD-B-11` đã thực hiện, phí 200.000 đồng; dịch vụ `ORD-B-12` chưa thực hiện, phí 100.000 đồng.
- Người nộp đã trả 300.000 đồng, phân bổ đúng hai dịch vụ. Quyền lợi chưa được kiểm tra.
- Tài liệu bổ sung của người đang được tiếp nhận cho biết tên Lê Gia Hòa, ngày sinh 06/05/1985; chưa có kết luận về quan hệ với `PAT-B-114`.
- `ORD-B-12` được duyệt hủy và hoàn đủ 100.000 đồng theo chính sách giả lập; chưa thực hiện chi hoàn.
- Kết quả của `ORD-B-11` đã phát hành dưới mã `PAT-B-301`.

Hãy trả lời:

1. Có đủ căn cứ gộp `PAT-B-301` và `PAT-B-114` chưa? Cần đưa hồ sơ vào nhánh nào?
2. Ngay khi nhận tài liệu, có được tự đổi mã người bệnh trên kết quả đã phát hành không?
3. Sau hủy phí nhưng trước chi hoàn, phí còn hiệu lực, tiền đang giữ và khoản chờ hoàn là bao nhiêu?
4. Có thể kết luận người bệnh phải chịu cuối cùng 200.000 đồng không? Vì sao?
5. Tài khoản tiếp nhận được tự làm những việc nào, và phải chuyển cho ai theo ma trận giả lập?

### Bài 4. Điều chỉnh định danh trên kết quả và đối chiếu từng bên chịu

**Đầu vào:** `PAT-D-081` có ngày sinh tự khai sai một ngày. Người có thẩm quyền đã xác nhận tài liệu `DOC-DEMO-D-08` thuộc đúng người này, không có hồ sơ trùng; cho phép sửa thuộc tính trên cùng mã. `RES-D-08` thuộc `ORD-D-08` trong `ENC-D-08` đã phát hành v1. Quy trình giả lập yêu cầu bản điều chỉnh định danh v2 có người duyệt, giữ v1 và không đổi nội dung chuyên môn. Tài khoản tiếp nhận chỉ được ghi tài liệu và gửi đề nghị; chưa được duyệt kết quả. Có một người nhận v1 đã được cấp quyền, `RECIPIENT-DEMO-D`.

Phí còn hiệu lực là 340.000 đồng, người nộp đã trả đủ 340.000 đồng. Bên bảo hiểm xác nhận chịu 200.000 đồng nhưng **chưa trả**, người bệnh chịu 140.000 đồng. Theo giả định riêng bài này, cơ sở chỉ chi hoàn phần thu thừa sau khi bảo hiểm thực trả, đối chiếu không còn cấn trừ và có phê duyệt. Sau đó bảo hiểm thực trả đủ 200.000 đồng và đề nghị hoàn 200.000 đồng được duyệt, chi thành công cho đúng người có quyền nhận.

**Đầu ra cần nộp:** (a) bảng thay đổi hồ sơ và phiên bản kết quả, gồm mã giữ nguyên, nguồn, người đề nghị/duyệt, lý do, thời điểm và phân phối lại; (b) hai dòng đối chiếu tiền ở lúc bảo hiểm chưa trả và sau chi hoàn; (c) kết quả mong đợi khi tiếp nhận thử ghi đè v1. Không cần tạo hay sửa bất kỳ nội dung chuyên môn nào.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

#### Bài 1

| Trường | Giá trị gợi ý |
|---|---|
| Hồ sơ / tên | `PAT-T-001` / Trần Mai Anh, nguồn người bệnh tự khai |
| Ngày sinh | Chưa biết, để trống có lý do; không ghi ngày 01/01 hay ngày ước đoán |
| Giấy tờ | Chưa xuất trình; chưa có giá trị định danh bên ngoài, không điền số giả |
| Trạng thái | `TỰ KHAI`, chưa được coi là đã đối chiếu |
| Việc bổ sung | Cần bổ sung ngày sinh và tài liệu theo quy trình; bộ phận tiếp nhận được phân công theo dõi; mốc nhắc là tham số cơ sở phải xác nhận, chưa suy ra hạn pháp lý |

Hai dữ liệu không tự điền là ngày sinh và số giấy tờ, vì chúng sẽ bị hiểu nhầm là thông tin thật. Trước tiếp nhận có hồ sơ `PAT-T-001` và lịch `APT-T-001`, chưa có `ENC`. Khi tiếp nhận thực tế theo quy trình, tạo lượt khám có mã riêng và liên kết đúng hồ sơ/lịch; không đổi mã lịch thành mã lượt khám hay coi trạng thái lịch là bằng chứng đã đến.

#### Bài 2

| Sự kiện | Hồ sơ đích và kết quả phải có |
|---|---|
| Kiểm tra sau gộp | Chuẩn hóa liên kết về `PAT-C-010`, nhận ra hai lịch cùng người và tài nguyên; ghi xung đột, giao bộ phận đặt lịch xử lý; giữ mã và trạng thái hai lịch khi chưa có quyết định |
| Đặt thêm qua mã cũ | Tra bí danh `PAT-C-020` sang `PAT-C-010`, kiểm tra lại tài nguyên theo khoảng 09:00–09:30; không tạo một lịch xác nhận thứ ba hoặc mở hồ sơ mới để vượt xung đột |
| Hủy khi chưa được duyệt | Hiển thị các lịch xung đột cho đúng vai trò, ghi đề nghị nếu quy trình cho phép; không tự hủy một lịch, không xóa lịch sử hoặc coi gộp là căn cứ hoàn tiền |

Không tạo lượt khám hoặc hoàn tiền chỉ vì có lịch trùng: đây là xung đột đặt lịch, còn tiếp nhận và chi hoàn có dữ kiện, quyền và điều kiện riêng. Mã bí danh phải tham gia kiểm tra để tránh lách quy tắc bằng mã hồ sơ cũ.

#### Bài 3

1. **Chưa đủ căn cứ gộp.** Cùng tên và liên hệ hộ gia đình không đủ; ngày sinh còn mâu thuẫn. Mở đối chiếu sai lệch và rà soát trùng theo thẩm quyền. Không suy ra tài liệu mới thuộc hồ sơ cũ chỉ vì tên giống nhau.
2. **Không tự đổi.** Giữ kết quả và liên kết hiện tại trong khi xác minh. Khi có quyết định mới, xử lý ảnh hưởng và bản phát hành theo quy trình lưu vết; không dùng sửa kết quả để thay cho quyết định xác minh.
3. Phí còn hiệu lực **200.000 đồng**; tiền đang giữ **300.000 đồng**; chờ hoàn **100.000 đồng**. Chưa có giao dịch chi hoàn thì chưa ghi “đã hoàn”.
4. **Chưa kết luận được.** 200.000 đồng là phí dịch vụ còn hiệu lực, không nhất thiết là phần người bệnh chịu. Quyền lợi và thỏa thuận chi trả chưa được kiểm tra.
5. Tiếp nhận có thể ghi nhận tài liệu, nguồn khai và đề nghị đối chiếu trong phạm vi quyền. Chuyển người được phân công đối chiếu xử lý sai lệch; quản trị dữ liệu xem xét hồ sơ trùng và xin phê duyệt nếu cần; thu ngân xử lý đề nghị hoàn được duyệt; bộ phận có thẩm quyền với kết quả xử lý bản phát hành khi có căn cứ. Không một thao tác tiếp nhận nào tự thay thế toàn bộ các quyết định này.

#### Bài 4

| Đối tượng | Đầu ra gợi ý |
|---|---|
| `PAT-D-081` | Sửa ngày sinh trên cùng mã, giữ giá trị trước/sau; tham chiếu `DOC-DEMO-D-08`, kết luận cùng người và quyết định sửa; không tạo mã mới hay sự kiện gộp |
| `ENC-D-08`, `ORD-D-08` | Giữ mã và liên kết, không tạo lại dịch vụ hoặc phí chỉ vì sửa thuộc tính |
| `RES-D-08` | Giữ v1; phát hành v2 điều chỉnh định danh theo quy trình và liên kết v1–v2; nội dung chuyên môn không đổi |
| Nhật ký và phân phối | Ghi mã sự kiện riêng, nguồn tài liệu, lý do sửa sai ngày sinh, tài khoản đề nghị/duyệt khác nhau theo phân quyền, thời điểm thực tế; gửi lại cho `RECIPIENT-DEMO-D` sau kiểm tra quyền hiện tại, lưu trạng thái gửi/xác nhận |

Đề bài chưa cấp tên tài khoản và thời điểm thực hiện nên các trường này phải lấy từ sự kiện được hệ thống ghi nhận, không bịa người phê duyệt. Quyền tiếp nhận không đủ để ghi đè v1; thao tác phải bị từ chối, còn đề nghị hợp lệ được chuyển đúng người có thẩm quyền. Cách này giữ được nguồn và bản đã từng phát hành.

| Mốc đối chiếu | Phần người bệnh / bảo hiểm chịu | Đã thu người nộp | Bảo hiểm thực trả | Đã hoàn | Tiền giữ từ người nộp / tổng thu ròng |
|---|---:|---:|---:|---:|---:|
| Đã xác nhận quyền lợi, bảo hiểm chưa trả | 140.000 / 200.000 | 340.000 | 0 | 0 | 340.000 / 340.000 |
| Bảo hiểm trả và hoàn thành công | 140.000 / 200.000 | 340.000 | 200.000 | 200.000 | 140.000 / 340.000 |

Đơn vị là đồng. Ở dòng đầu, 200.000 đồng là phần bảo hiểm đã chấp nhận nhưng chưa thanh toán, không cộng lần nữa vào tiền thực thu; chưa ghi “đã hoàn”. Ở dòng sau, tổng thu ròng là `340.000 + 200.000 − 200.000 = 340.000`, khớp phí còn hiệu lực. Không tự chuyển khoản bảo hiểm đang chờ thành nghĩa vụ của người bệnh.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số giấy tờ không nên là khóa duy nhất nối toàn bộ lịch sử của người bệnh?
2. “Chưa xuất trình giấy tờ” và “đang xử lý sai lệch” khác nhau thế nào về việc cần làm tiếp?
3. Một hồ sơ đã đối chiếu có luôn giữ trạng thái đó vĩnh viễn không? Vì sao?
4. Vì sao gộp hồ sơ không tự hợp nhất quyền người đại diện hoặc quyền xem kết quả?
5. Điểm khác nhau giữa sửa liên kết hồ sơ của kết quả và sửa định danh trên một bản kết quả đã phát hành là gì?
6. Vì sao cơ chế nhận biết yêu cầu gửi lại sau lỗi mạng không thay thế việc rà soát hồ sơ trùng?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Giấy tờ có thể thiếu, được bổ sung hoặc cần sửa; người đại diện còn có giấy tờ riêng. Khóa nội bộ bền vững giữ liên kết lịch sử, còn định danh bên ngoài phải có loại, chủ thể, phạm vi và nguồn xác nhận.
2. Trường hợp đầu cần bổ sung và đối chiếu theo quy trình; trường hợp sau đã có mâu thuẫn phải giải thích và chuyển đúng thẩm quyền. Gộp chung hai trạng thái sẽ che mất điều kiện được phép sửa hoặc gộp.
3. Không. Bằng chứng mới có thể mâu thuẫn với kết luận cũ; cần mở lại đối chiếu và giữ lịch sử, không xóa lần xác nhận trước để giả vờ chưa từng có sai lệch.
4. Quyền có thể chỉ hiệu lực cho một thời kỳ, lượt khám hoặc mục đích. Cùng người bệnh không chứng minh mọi người từng đại diện hoặc từng xem dữ liệu còn được phép xem toàn bộ lịch sử sau gộp.
5. Sửa liên kết quyết định kết quả được tra qua hồ sơ nào; sửa bản phát hành thay đổi thông tin trên tài liệu từng gửi ra. Việc thứ hai có thể cần bản điều chỉnh, quan hệ phiên bản và phân phối lại; cả hai đều không tự cho phép sửa nội dung chuyên môn.
6. Cùng một yêu cầu gửi lại cần trả kết quả cũ để không tạo giao dịch kép. Hai lần đăng ký độc lập có thể mang yêu cầu khác nhau nhưng cùng một người; vẫn phải tìm ứng viên và đối chiếu có căn cứ, không dựa riêng vào cơ chế gửi lại.

</details>

## Checklist nghiệm thu

- [ ] Đăng ký thiếu ngày sinh hoặc giấy tờ vẫn cấp mã nội bộ duy nhất, không buộc dùng giá trị giả.
- [ ] Bản ghi phân biệt nguồn tự khai, nhãn tạm, phần chưa biết và dữ liệu đã đối chiếu; tra được người khai.
- [ ] Bổ sung định danh không tạo lại hồ sơ; cập nhật giấy tờ của người đại diện không ghi thành giấy tờ người bệnh.
- [ ] Cùng tên hoặc cùng liên hệ chỉ tạo ứng viên; trường hợp ngày sinh mâu thuẫn không tự gộp.
- [ ] Gộp có căn cứ, phê duyệt, ánh xạ nguồn–đích và danh sách ảnh hưởng; mã giao dịch cũ còn truy vết được.
- [ ] Tra và ghi qua mã bí danh được định tuyến có kiểm soát; giao dịch đang mở phải kiểm tra lại trạng thái sau gộp.
- [ ] Kiểm tra lịch trùng sau gộp và khi đặt qua mã cũ; không tự xóa lịch hay hủy lượt khám để làm hết cảnh báo.
- [ ] Tài khoản tiếp nhận, thu ngân và người duyệt được thử cả quyền được phép lẫn quyền phải bị từ chối; không lộ ảnh giấy tờ ngoài phạm vi.
- [ ] Hủy dịch vụ đã thu tách trạng thái hủy phí, duyệt hoàn, chi hoàn và gửi lại; tổng hoàn không tăng do cùng yêu cầu được gửi lại.
- [ ] Bảng viện phí phân biệt phần từng bên chịu, tiền đã thu, bảo hiểm chấp nhận/thực trả và tiền đang giữ; số tổng khớp theo từng mốc.
- [ ] Kết quả điều chỉnh giữ bản đã phát hành, quan hệ phiên bản, lý do, người duyệt và nơi nhận được phép; quyền hành chính không sửa nội dung chuyên môn.
- [ ] Thử cập nhật đồng thời và gộp nhầm; không ghi đè quyết định mới hoặc xóa nhật ký khi khôi phục liên kết.

## Tổng kết

Một luồng đăng ký tốt cho phép thông tin ban đầu chưa hoàn chỉnh nhưng không cho phép lịch sử trở nên mơ hồ. Khi hoàn tất bổ sung định danh, phải trả lời được: hồ sơ hiện trỏ tới ai, căn cứ nào xác nhận, những giao dịch nào bị ảnh hưởng, ai được xem hoặc sửa và mỗi khoản viện phí cuối cùng do bên nào chịu.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để tham khảo mô hình dữ liệu và lưu vết, được đối chiếu theo bản FHIR R4 4.0.1. Chúng không quy định luồng xác minh giấy tờ, thời hạn bổ sung hay quyền lợi bảo hiểm cụ thể tại Việt Nam; các quy tắc vận hành trong bài vẫn là giả định cần cơ sở xác nhận.

1. [HL7 FHIR R4 — Patient](https://hl7.org/fhir/R4/patient.html)  
   Tra dữ liệu hành chính người bệnh, `identifier`, `active`, `contact` và `link`; phần quản lý liên kết hỗ trợ phân tích hồ sơ trùng và hồ sơ được thay thế. Không dùng cấu trúc dữ liệu này làm thuật toán tự kết luận cùng người.
2. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html)  
   Tra nguồn gốc tạo hoặc sửa một phiên bản dữ liệu, tác nhân và đối tượng nguồn; dùng để làm rõ bằng chứng và lịch sử khi bổ sung hoặc sửa định danh.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html)  
   Tra mô hình sự kiện phục vụ kiểm tra an ninh và truy cập, gồm tác nhân, thời điểm, đối tượng và kết quả; phân biệt nhật ký sử dụng dữ liệu với nguồn gốc phiên bản ở Provenance.
