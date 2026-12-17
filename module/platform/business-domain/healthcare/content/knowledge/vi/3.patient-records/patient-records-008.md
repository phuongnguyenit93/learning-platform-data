# Tạo hồ sơ tạm và xác minh trước khi hợp nhất vào hồ sơ chính

> **Trọng tâm bài học:** Thiết kế vòng đời hồ sơ tạm, kết luận xác minh và đề nghị hợp nhất sao cho từng bước có căn cứ, người chịu trách nhiệm và bằng chứng hoàn tất. **Nguyên tắc cốt lõi:** Chỉ hợp nhất khi đã xác minh cùng người và được phê duyệt; đổi định danh không được âm thầm gộp lượt, sửa kết quả, thay đổi khoản phải trả hoặc mở rộng quyền xem.

## Mục tiêu học tập

- Phân biệt hồ sơ tạm, trạng thái xác minh, yêu cầu hợp nhất và các đối tượng lịch hẹn, lượt khám, chỉ định, kết quả.
- Thiết kế dữ liệu tối thiểu và các nhánh xử lý khi đủ căn cứ, thiếu căn cứ hoặc có mâu thuẫn danh tính.
- Lập bộ quy tắc hợp nhất có nguồn–đích, phê duyệt, ánh xạ mã cũ và đối soát hệ thống nhận.
- Kiểm chứng không nhân đôi lịch hẹn, lượt và chứng từ khi thao tác được gửi lại qua mã tạm hoặc mã chính.
- Tính và đối chiếu phần người bệnh chịu, phần bên chi trả chịu, tiền đã thu và đã hoàn trước/sau thay đổi định danh.
- Xác định quyền được phép, dữ liệu cần lưu vết và điều kiện xử lý điều chỉnh kết quả hoặc nghi hợp nhất nhầm.

## Hồ sơ tạm giải quyết việc gì?

Trong vận hành cơ sở y tế, có lúc cần ghi nhận một người đến sử dụng dịch vụ nhưng chưa đủ thông tin để xác định họ đã có hồ sơ hay chưa. Người đó có thể chưa cung cấp được thông tin định danh, thông tin trên lịch hẹn khác với thông tin khi tiếp nhận, hoặc hệ thống tra cứu hồ sơ chính đang gián đoạn. Nếu nhân viên buộc phải chọn ngay một hồ sơ có vẻ giống, lượt khám, kết quả và khoản thu có thể bị gắn sang người khác. Nếu tự tạo hồ sơ chính mới mà không có bước đối soát, cơ sở lại tích lũy hồ sơ trùng.

**Hồ sơ tạm là một định danh vận hành có kiểm soát trong khi chờ xác minh danh tính, không phải hồ sơ giả và cũng không phải bằng chứng rằng người này chưa từng đến cơ sở.** Nó cho phép tiếp nhận và ghi nhận giao dịch trong phạm vi được cơ sở cho phép, đồng thời làm rõ phần thông tin nào còn chưa chắc chắn.

Bài học tập trung vào vòng đời hồ sơ tạm, xác minh và hợp nhất hồ sơ người bệnh trong hệ thống vận hành y tế. Các vai trò, mã, dữ kiện và khoản tiền dưới đây đều là giả lập. Đây không phải hướng dẫn chẩn đoán, điều trị hay quy định pháp lý về giấy tờ, bảo hiểm. Cơ sở phải ban hành riêng tiêu chuẩn xác minh, phân quyền và quy trình tài chính phù hợp với mô hình hoạt động của mình.

Một thiết kế tốt phải đồng thời đạt ba mục tiêu:

- Không chọn nhầm người chỉ để hoàn thành màn hình tiếp nhận.
- Không mất liên kết giữa người bệnh và các nghiệp vụ đã phát sinh trong lúc thông tin còn tạm.
- Không xóa dấu vết khi hồ sơ tạm được xác minh, chuyển thành hồ sơ chính hoặc hợp nhất vào hồ sơ đã có.

## 1. Phân biệt các đối tượng trước khi thiết kế hợp nhất

| Đối tượng | Trả lời câu hỏi | Quan hệ với hồ sơ tạm |
|---|---|---|
| Hồ sơ người bệnh | Hệ thống đang ghi nhận người nào, với mức xác minh nào? | Có mã nội bộ duy nhất, trạng thái xác minh và nguồn thông tin |
| Lịch hẹn | Người đó dự kiến đến đâu, lúc nào, dùng dịch vụ gì? | Có thể được đặt bằng hồ sơ tạm; không đồng nghĩa đã có lượt khám |
| Lượt khám hoặc lượt tiếp nhận | Lần sử dụng dịch vụ cụ thể đã được mở là lần nào? | Có mã lượt riêng, trạng thái và thời điểm; vẫn tồn tại sau khi hợp nhất hồ sơ |
| Chỉ định dịch vụ | Dịch vụ nào được yêu cầu trong một lượt? | Giữ mã chỉ định, người tạo, trạng thái thực hiện và mối liên hệ với lượt |
| Kết quả | Thông tin đầu ra của chỉ định nào, ở phiên bản nào? | Không phải dữ liệu nhân khẩu học để sao chép đè khi hợp nhất |
| Chứng từ viện phí | Ai phải trả, đã thu hoặc hoàn bao nhiêu cho nghiệp vụ nào? | Gắn với lượt, dịch vụ và bên chịu phí; không được thu hoặc hoàn lại chỉ vì đổi mã hồ sơ |
| Quyền lợi bảo hiểm/bên chi trả | Giao dịch nào đủ điều kiện chi trả và theo xác nhận nào? | Phải xác minh độc lập; tìm thấy hồ sơ chính không tự xác nhận quyền lợi |

Ví dụ, hồ sơ tạm `NB-TMP-DEMO-008` có lịch hẹn `HEN-DEMO-081`, lượt `LK-DEMO-081`, chỉ định `CD-DEMO-081` và kết quả `KQ-DEMO-081`. Khi hồ sơ này được hợp nhất vào `NB-MAIN-DEMO-032`, hệ thống không tạo lại bốn đối tượng trên. Hệ thống cập nhật liên kết tra cứu theo thiết kế, giữ mã nghiệp vụ và nguồn gốc ban đầu.

**Hợp nhất hồ sơ người bệnh không có nghĩa là gộp hai lượt khám thành một, gộp hai lịch hẹn, hủy một chỉ định hoặc phát hành lại một kết quả.** Mỗi việc đó là một quyết định nghiệp vụ riêng, có điều kiện và quyền thực hiện riêng.

## 2. Khi nào tạo hồ sơ tạm, khi nào không?

### 2.1. Các tình huống phù hợp

- Người đến tiếp nhận chưa cung cấp đủ thông tin để đối chiếu với hồ sơ hiện có.
- Có nhiều ứng viên giống nhau và chưa đủ căn cứ chọn một hồ sơ.
- Thông tin từ kênh đặt lịch thiếu nguồn xác minh hoặc có khác biệt cần làm rõ.
- Chưa xác định được danh tính nhưng cơ sở cần mở luồng tiếp nhận theo quy trình riêng đã được phê duyệt.
- Hệ thống định danh trung tâm không phản hồi, trong khi hệ thống nghiệp vụ vẫn được phép tiếp nhận bằng mã tạm.

Hồ sơ tạm phải ghi lý do cụ thể, chẳng hạn `CHUA_DU_THONG_TIN`, `NHIEU_UNG_VIEN` hoặc `TRA_CUU_GIAN_DOAN`. Lý do giúp phân công xử lý tiếp; không dùng một nhãn chung để che mọi lỗi.

### 2.2. Không dùng hồ sơ tạm để lách kiểm soát

Không tạo hồ sơ tạm chỉ vì nhân viên không muốn tìm kiếm, muốn bỏ qua cảnh báo trùng, muốn dùng lại hạn mức của bên chi trả, hoặc muốn tách khoản phải trả của cùng một giao dịch. Cũng không dùng một hồ sơ chung kiểu “khách chưa rõ thông tin” cho nhiều người.

Nếu đã tìm thấy đúng hồ sơ và hoàn tất xác minh theo quy trình, dùng hồ sơ hiện có. Nếu nghi hồ sơ có sai thông tin hoặc người đến không phải chủ hồ sơ, chuyển sang luồng làm rõ; không sửa một hồ sơ bất kỳ cho giống người đang đứng trước quầy.

### 2.3. Nguyên tắc tối thiểu khi tiếp nhận

1. Tìm kiếm bằng những dữ kiện được phép sử dụng và đã có trong tình huống.
2. Nếu chưa xác định đủ chắc chắn, tạo một mã tạm duy nhất cho đúng một người đang được tiếp nhận.
3. Ghi rõ dữ kiện chưa biết thay vì điền giá trị giả để vượt qua trường bắt buộc.
4. Gắn người chịu trách nhiệm xử lý xác minh tiếp theo và thời hạn nội bộ.
5. Cho phép các bước nghiệp vụ theo ma trận quyền và điều kiện của cơ sở; không suy rằng mọi nghiệp vụ đều được mở chỉ vì đã có mã tạm.

Việc chưa xác minh danh tính không được biến thành một quy tắc phần mềm cứng khiến cơ sở không thể thực hiện quy trình tiếp nhận đặc biệt đã được phê duyệt. Ngược lại, việc đã tiếp nhận không làm mất nghĩa vụ xác minh về sau.

## 3. Dữ liệu tối thiểu và cách biểu diễn sự chưa chắc chắn

Mã tạm nên do hệ thống cấp, không chứa tên, số điện thoại, số giấy tờ hoặc thông tin sức khỏe. Mã cần duy nhất trong phạm vi các hệ thống sẽ trao đổi với nhau. Nếu nhiều điểm tiếp nhận có thể tạo mã khi mất kết nối, phải có cơ chế tránh trùng mã và đối soát khi kết nối lại.

| Nhóm dữ liệu | Ví dụ giả lập | Quy tắc cần làm rõ |
|---|---|---|
| Mã hồ sơ | `NB-TMP-DEMO-008` | Không tái sử dụng cho người khác, kể cả sau hợp nhất |
| Loại hồ sơ | `TAM` | Hiển thị rõ trên các màn hình liên quan |
| Trạng thái xác minh | `CHUA_XAC_MINH` | Tách khỏi trạng thái lượt khám và trạng thái thanh toán |
| Thông tin nhận biết do người cung cấp khai báo | Nhãn học tập `NGUOI-DEMO-A` | Lưu nguồn và mức xác minh; nhãn ví dụ không phải tên thực |
| Dữ kiện còn thiếu | Ngày sinh: chưa biết | Không mặc định ngày đầu năm hoặc sao chép từ ứng viên gần giống |
| Thông tin liên hệ | `LIENHE-DEMO-A` | Là nhãn giả lập, không phải số có thể gọi; liên hệ chung không chứng minh cùng người |
| Nguồn và thời điểm tiếp nhận | Quầy `Q-DEMO-01`, ngày `15/10/2028` | Lưu được người thao tác và kênh phát sinh |
| Lý do tạo tạm | `NHIEU_UNG_VIEN` | Không dùng nội dung tự do thay cho toàn bộ mã lý do |
| Người/nhóm xử lý tiếp | Nhóm xác minh `XM-DEMO` | Không để hồ sơ tạm trở thành việc không ai sở hữu |
| Liên kết nghiệp vụ | `HEN-DEMO-081`, `LK-DEMO-081` | Tạo và cập nhật có kiểm soát, không nhập lại bằng tay nếu đã tồn tại |
| Nguồn bằng chứng xác minh | Tham chiếu chứng cứ `BC-DEMO-081` | Chỉ lưu loại/tham chiếu và dữ liệu thực sự cần; hạn chế sao chụp không cần thiết |

Cần phân biệt ít nhất ba trạng thái của một trường: **chưa biết**, **đã khai báo nhưng chưa xác minh**, và **đã xác minh**. Một trường còn có thể bị đánh dấu **có mâu thuẫn**. Không thể mô tả đầy đủ tình huống chỉ bằng một ô “đã xác minh” cho cả hồ sơ.

Ví dụ, thông tin liên hệ có thể đã được kiểm tra nhưng ngày sinh vẫn có mâu thuẫn. Hệ thống phải hiển thị đúng phạm vi xác minh; không biến kiểm tra thành công một kênh liên hệ thành xác nhận toàn bộ danh tính.

Không yêu cầu thêm dữ liệu nhạy cảm nếu dữ liệu đó không cần cho mục đích xác minh đã được phê duyệt. Dữ liệu thử nghiệm phải là dữ liệu giả lập, không sao chép hồ sơ người bệnh thực vào môi trường học tập.

## 4. Vòng đời hồ sơ tạm và hồ sơ đề nghị hợp nhất

Nên tách hai loại trạng thái để không trộn “đã xác minh là ai” với “đã chạy xong thao tác hợp nhất hay chưa”.

### 4.1. Trạng thái xác minh danh tính

| Trạng thái | Ý nghĩa | Đường đi tiếp |
|---|---|---|
| Chưa xác minh | Mới ghi nhận người cần tiếp nhận | Phân công và bắt đầu xác minh |
| Đang xác minh | Đang đối chiếu thông tin với nguồn được phép | Đủ căn cứ, chưa đủ căn cứ hoặc phát hiện mâu thuẫn |
| Chờ bổ sung | Chưa có đủ dữ kiện kết luận | Giữ mã tạm, theo dõi bổ sung theo thời hạn nội bộ |
| Có mâu thuẫn | Dữ kiện không tương thích hoặc có dấu hiệu gắn nhầm | Dừng quyết định hợp nhất, chuyển người có thẩm quyền |
| Đã xác minh | Đạt tiêu chuẩn nội bộ cho kết luận danh tính | Dùng lại hồ sơ phù hợp hoặc xác lập hồ sơ chính mới |

Kết luận “đã xác minh” cần ghi rõ **xác minh người này là chủ hồ sơ nào** hoặc **chưa có hồ sơ chính phù hợp sau khi đã hoàn tất tìm kiếm trong phạm vi quy định**. Không dùng trạng thái này để nói rằng mọi thông tin lâm sàng trong hồ sơ đã được kiểm tra.

### 4.2. Trạng thái yêu cầu hợp nhất

Một yêu cầu hợp nhất có thể đi qua:

```mermaid
flowchart TD
    A["Đề nghị có nguồn, đích và căn cứ"] --> B["Đang thẩm định"]
    B -->|"Đạt điều kiện và được duyệt"| C["Đã phê duyệt"]
    B -->|"Không đủ căn cứ hoặc không hợp lệ"| D["Từ chối có lý do"]
    C -->|"Kiểm tra lại phạm vi tác động"| E["Đang thực hiện"]
    E --> F["Đối soát liên kết, quyền và tài chính"]
    F -->|"Đủ bằng chứng trong phạm vi cam kết"| G["Hoàn tất"]
    E -->|"Thực thi chưa rõ kết quả"| H["Lỗi cần đối soát"]
    F -->|"Chênh lệch hoặc thiếu xác nhận"| H
    H -->|"Tra trạng thái, khắc phục và chống trùng"| F
```

Sơ đồ mô tả yêu cầu hợp nhất, không thay cho trạng thái xác minh danh tính. Nhánh lỗi phải tra kết quả từng bước trước khi thử lại; không mặc định chạy lại toàn bộ thao tác chuyển dữ liệu.

Ngoài ra cần quy định quyền rút hoặc hủy đề nghị trước thời điểm thực thi. Hủy đề nghị không hủy hồ sơ, lượt khám hoặc khoản thu.

Nếu không có hồ sơ chính phù hợp, hồ sơ tạm có thể được **chuyển loại thành hồ sơ chính** sau khi đủ điều kiện. Cơ sở cũng có thể dùng phương án tạo định danh chính mới và ánh xạ mã tạm sang đó. Phải chọn rõ một thiết kế, tránh tự tạo đồng thời hai hồ sơ chính cho cùng kết luận xác minh.

Nếu có hồ sơ chính phù hợp, tạo đề nghị hợp nhất từ nguồn tạm đến đích chính. Hồ sơ nguồn sau hợp nhất chuyển sang trạng thái vòng đời `DA_HOP_NHAT`, chỉ còn dùng để tra cứu lịch sử và phân giải mã cũ, không dùng để mở thêm giao dịch mới. Hồ sơ đích vẫn giữ mã chính. Chỉ đánh dấu nguồn đã hợp nhất khi các kiểm tra hoàn tất theo tiêu chí đã định.

Không tự hợp nhất vì hồ sơ đã quá hạn xử lý. Quá hạn là lý do nhắc việc hoặc nâng cấp xử lý, không phải bằng chứng danh tính.

## 5. Luồng nghiệp vụ từ tiếp nhận đến xác minh

### Bước 1: Tìm kiếm trước khi tạo

Nhân viên tiếp nhận tìm hồ sơ trong phạm vi được cấp quyền. Kết quả tìm kiếm cần đủ để phân biệt ứng viên nhưng không phơi bày nội dung khám, kết quả hoặc khoản nợ của người khác. Có thể chỉ hiển thị các trường định danh đã che bớt theo vai trò.

Không tìm thấy kết quả không đồng nghĩa chắc chắn là người mới: có thể do khác cách ghi tên, thiếu dữ kiện, giới hạn tra cứu theo đơn vị hoặc hệ thống chưa đồng bộ. Hệ thống nên cho biết nguồn tra cứu và tình trạng kết nối để nhân viên không hiểu sai một lỗi kỹ thuật thành “chưa có hồ sơ”.

### Bước 2: Cấp mã tạm và gắn nghiệp vụ tiếp nhận

Hệ thống kiểm tra yêu cầu tạo trùng do bấm lại, gửi lại khi mạng chậm hoặc hai quầy xử lý đồng thời. Một yêu cầu tiếp nhận gửi lại với cùng mã yêu cầu phải trả về cùng kết quả, không tạo thêm hồ sơ và lượt mới.

Mã tạm được gắn với lịch hẹn hoặc lượt đã có bằng liên kết rõ ràng. Nếu cần mở lượt mới, lượt có mã riêng. Biên nhận hoặc công cụ nhận diện trong quy trình tiếp nhận phải cho phép đối chiếu người và lượt theo chính sách cơ sở, không chỉ dựa vào số thứ tự hàng đợi.

### Bước 3: Thu thập và đối chiếu căn cứ

Người xác minh đối chiếu thông tin khai báo, dữ kiện lịch sử được phép xem và các nguồn chứng cứ được cơ sở chấp nhận. Mỗi căn cứ ghi nhận được nguồn, thời điểm, người kiểm tra và kết luận.

Điểm tương đồng do phần mềm tính ra chỉ là công cụ xếp thứ tự ứng viên. Tên giống nhau, cùng thông tin liên hệ, cùng địa chỉ hoặc cùng người thanh toán đều có thể xảy ra với nhiều người. Các dấu hiệu này không đủ làm điều kiện hợp nhất tự động. Ngược lại, khác cách viết tên không đủ để kết luận là hai người khác nhau.

Một mã định danh có vẻ trùng nhưng nguồn nhập không đáng tin hoặc có mâu thuẫn cũng phải được thẩm định. Quy tắc “trùng một trường thì hợp nhất” tạo ra rủi ro lớn khi dữ liệu ban đầu đã nhập sai.

### Bước 4: Kết luận và chọn nhánh

| Kết luận | Hành động nghiệp vụ |
|---|---|
| Đủ căn cứ là người thuộc một hồ sơ chính đã có | Lập đề nghị hợp nhất có nguồn và đích cụ thể |
| Đủ căn cứ xác lập người mới theo phạm vi tra cứu quy định | Chuyển thành hồ sơ chính hoặc cấp mã chính theo thiết kế đã chọn |
| Chưa đủ căn cứ | Tiếp tục hồ sơ tạm, ghi phần còn thiếu và người xử lý |
| Có mâu thuẫn hoặc nghi gắn sai người | Giữ nguyên dữ liệu gốc, chặn hợp nhất, chuyển thẩm định |
| Có nhiều hồ sơ có thể cùng người nhưng chưa xác định đích | Tạo hồ sơ vụ việc đối soát, không chọn đích tùy tiện |

### Bước 5: Phê duyệt trước khi thực thi

Đề nghị cần chỉ rõ mã nguồn, mã đích, căn cứ cùng người, trường dữ liệu có mâu thuẫn, giao dịch đang mở, tác động tài chính và các hệ thống liên quan. Người phê duyệt xem được bảng so sánh phù hợp với quyền; không cần được cấp toàn bộ nội dung chuyên môn chỉ để duyệt định danh.

Có thể áp dụng nguyên tắc người đề nghị khác người phê duyệt cho hợp nhất có dữ liệu nghiệp vụ. Ngưỡng áp dụng phải được cơ sở xác định, đặc biệt khi đã có kết quả phát hành hoặc giao dịch tài chính. Tài khoản kỹ thuật chạy tác vụ không thay thế trách nhiệm phê duyệt nghiệp vụ.

## 6. Hợp nhất có kiểm soát, không phải chép đè hồ sơ

### 6.1. Điều kiện đầu vào

Trước khi thực hiện phải kiểm tra:

- Nguồn và đích tồn tại, khác nhau, thuộc phạm vi được phép và chưa bị thay đổi bởi một yêu cầu khác.
- Có kết luận xác minh cùng người và quyết định phê duyệt còn hiệu lực.
- Hồ sơ đích không đang trỏ sang một hồ sơ khác mà yêu cầu chưa tính đến.
- Đã liệt kê các lượt đang mở, chỉ định đang thực hiện, kết quả đã phát hành và chứng từ tài chính liên quan.
- Đã quyết định cách xử lý từng trường nhân khẩu học mâu thuẫn, không để cơ chế “bản ghi mới nhất thắng” tự giải quyết.
- Các hệ thống nhận dữ liệu có phương án đối soát; không có lỗi kết nối bị bỏ qua mà vẫn tuyên bố hoàn tất toàn bộ.

Nếu dữ kiện thay đổi sau lúc phê duyệt, chẳng hạn xuất hiện lượt mới trên mã nguồn, phải đánh giá lại chênh lệch trước thực thi. Bản phê duyệt dựa trên một ảnh chụp cũ không được âm thầm áp dụng cho tác động mới ngoài phạm vi đó.

### 6.2. Bảng quyết định dữ liệu

| Thành phần | Xử lý khi hợp nhất | Điều không được suy diễn |
|---|---|---|
| Mã hồ sơ nguồn | Giữ như bí danh lịch sử, ánh xạ đến mã chính | Không cấp mã cũ cho người khác |
| Họ tên và dữ kiện định danh | Chọn giá trị theo căn cứ và lưu lịch sử thay đổi | Không lấy trường không rỗng làm đúng mặc định |
| Thông tin liên hệ | Giữ nguồn, thời điểm, trạng thái xác minh và hiệu lực | Không dùng thông tin liên hệ chung để gộp cả gia đình |
| Lịch hẹn | Quy về định danh đã xác minh, kiểm tra trùng và chồng lấn | Không tự hủy mọi lịch giống giờ |
| Lượt khám | Giữ từng mã lượt và liên kết nguồn gốc | Không gộp diễn biến của hai lượt chỉ vì cùng người |
| Chỉ định và kết quả | Giữ nguyên mã, phiên bản, quan hệ chỉ định–kết quả | Không biến hợp nhất thành chỉnh sửa nội dung kết quả |
| Chứng từ viện phí | Giữ chứng từ gốc, đối chiếu liên kết và tổng tiền | Không phát sinh thu, hoàn hoặc khấu trừ lặp |
| Quyền lợi và yêu cầu chi trả | Đối chiếu theo lượt, thời điểm dịch vụ và xác nhận của bên chi trả | Không tự áp dụng quyền lợi lịch sử cho mọi lượt |
| Tài liệu đã phát hành | Giữ bản gốc và tham chiếu điều chỉnh nếu cần theo quy trình | Không sửa âm thầm bản đã ký hoặc đã gửi |
| Quyền truy cập đại diện | Rà soát theo quan hệ và phạm vi ủy quyền | Không cộng dồn quyền xem hồ sơ của các tài khoản |

### 6.3. Thời điểm chuyển đổi và tính toàn vẹn

Cơ sở cần chọn rõ cách kiểm soát ghi trong lúc hợp nhất: tạm khóa thao tác gây xung đột trong khoảng chuyển đổi, hoặc cho phép ghi có kiểm soát rồi đồng bộ phần phát sinh. Không được ngầm giả định mọi màn hình đều ngừng hoạt động.

Các tình huống cần xử lý gồm nhân viên mở màn hình cũ trước hợp nhất rồi bấm lưu sau hợp nhất; chỉ định mới được gửi bằng mã tạm; hệ thống kết quả gửi lại một thông điệp cũ; và tác vụ hợp nhất được chạy lại sau lỗi. Mỗi tình huống phải phân giải về đúng hồ sơ, không nhân đôi đối tượng và không mất thông điệp.

Mã tác vụ hợp nhất, chẳng hạn `HN-DEMO-081`, cần dùng để nhận diện lần thực thi. Gửi lại cùng yêu cầu không tạo lần hợp nhất thứ hai. Nếu kết quả thực thi chưa rõ, hệ thống tra lại trạng thái và đối soát thay vì thực hiện lại vô điều kiện.

Khi có nhiều ứng viên trùng, tránh chuỗi ánh xạ vòng như A → B và B → A. Nếu A đã hợp nhất vào B, tìm kiếm bằng A phải dẫn đến đúng hồ sơ hiệu lực và vẫn cho biết nguồn lịch sử theo quyền. Không cho phép mở giao dịch mới trên A như một người độc lập.

### 6.4. Hoàn tất và đồng bộ ngoài hệ thống chính

Một hồ sơ đã được hợp nhất ở hệ thống trung tâm chưa chắc đã cập nhật xong tại hệ thống xét nghiệm, chẩn đoán hình ảnh, dược, viện phí hoặc cổng người bệnh. Cần có danh sách hệ thống đích, mã thông điệp, xác nhận tiếp nhận và trạng thái đối soát.

Tiêu chí hoàn tất phải nói rõ phạm vi. Nếu trung tâm đã đổi định danh nhưng một hệ thống nhận chưa xác nhận, hiển thị “đã cập nhật trung tâm, chờ đồng bộ hệ thống đích”, không hiển thị chung “hoàn tất” khiến nhân viên tưởng mọi nơi đã nhất quán. Có hàng chờ xử lý lỗi và người chịu trách nhiệm; không gửi lặp không giới hạn mà không cảnh báo.

## 7. Quyền truy cập và trách nhiệm trong xác minh

Bảng dưới là một mô hình phân quyền minh họa, không phải mặc định cho mọi cơ sở:

| Vai trò | Quyền cần thiết | Giới hạn quan trọng |
|---|---|---|
| Nhân viên tiếp nhận | Tìm hồ sơ theo phạm vi, tạo tạm, ghi nguồn khai báo, gửi đề nghị xác minh | Không tự hợp nhất khi chưa được cấp quyền; không xem kết quả của ứng viên chỉ để tìm đúng người |
| Nhân viên xác minh | Xem dữ kiện định danh và chứng cứ cần thiết, lập kết luận, đề xuất đích | Không tự sửa nội dung kết quả hoặc chứng từ thu tiền |
| Người phê duyệt quản lý hồ sơ | Duyệt hoặc từ chối hợp nhất, quyết định xử lý mâu thuẫn theo thẩm quyền | Không bỏ qua căn cứ chỉ vì hai hồ sơ gần giống |
| Bộ phận chuyên môn phụ trách dữ liệu | Đối soát liên kết lượt, chỉ định, kết quả theo nhiệm vụ được giao | Chỉnh sửa nội dung phải đi theo quy trình chuyên môn riêng có lưu vết |
| Thu ngân/kế toán | Xem chứng từ, đối soát bên chịu phí, xử lý thu/hoàn trong phạm vi được giao | Hợp nhất không phải lệnh hoàn tiền hay chuyển khoản phải thu |
| Nhân viên bảo hiểm/bên chi trả | Kiểm tra thông tin và tình trạng quyền lợi cần thiết cho giao dịch | Không dùng hồ sơ chính làm bằng chứng duy nhất về đủ điều kiện |
| Tài khoản tích hợp | Nhận/gửi đúng loại thông điệp và phạm vi dữ liệu | Không có quyền xem toàn bộ hồ sơ chỉ vì phục vụ đồng bộ |
| Người kiểm tra nhật ký | Xem nhật ký và kết quả đối soát theo nhiệm vụ | Không thay đổi bằng chứng hoặc xóa dấu vết |

Hệ thống cần ghi nhận cả việc xem chứng cứ nhạy cảm và hành động hợp nhất khi chính sách yêu cầu. Nhật ký không nên sao chép toàn bộ giấy tờ hay kết quả vào phần mô tả lỗi.

Sau hợp nhất, phải xét lại quyền trên cổng người bệnh, tài khoản đại diện và giấy ủy quyền. Quyền truy cập vào hồ sơ tạm không mặc nhiên cho phép xem toàn bộ lịch sử của hồ sơ chính. Ngược lại, người đang có quyền hợp lệ với hồ sơ chính cũng không được tự nhận mọi quyền đại diện ghi nhầm trên hồ sơ tạm. Việc đổi định danh không được tạo ra một kênh lộ thông tin.

## 8. Kiểm soát viện phí và quyền lợi khi đổi định danh

Một hồ sơ tạm vẫn có thể có khoản tạm ứng, dịch vụ đã thu tiền, khoản bên chi trả dự kiến chịu hoặc khoản đang chờ xác nhận. Do đó cần đối soát theo **giao dịch**, không chỉ cộng một số dư ở cấp hồ sơ.

Trước và sau hợp nhất, ít nhất phải kiểm tra:

- Có cùng tập mã lượt, chỉ định và chứng từ hay có chênh lệch được giải thích không.
- Tổng giá dịch vụ, khoản người bệnh chịu, khoản bên chi trả chịu, tiền đã thu và tiền đã hoàn có giữ nguyên nếu chỉ thay đổi định danh không.
- Có chứng từ nào bị nhân đôi vì cả mã tạm và mã chính đều được hệ thống ngoài gửi lại không.
- Khoản nào mới dự kiến được bảo hiểm/bên chi trả chịu, khoản nào đã được xác nhận, khoản nào bị từ chối hoặc đang đối soát.
- Ai chịu khoản chênh lệch sau một quyết định quyền lợi riêng; quyết định nào và phiên bản nào là căn cứ.

### Ví dụ số tiền giả lập

Chỉ định `CD-DEMO-081` có giá 300.000 đồng. Theo một xác nhận chi trả **giả lập đã được duyệt cho đúng dịch vụ và lượt này**, bên chi trả chịu 180.000 đồng, người bệnh chịu 120.000 đồng. Phiếu thu `PT-DEMO-081` ghi nhận đã thu người bệnh 120.000 đồng; bên chi trả chưa chuyển tiền.

```text
Giá dịch vụ:                         300.000 đồng
Phần người bệnh chịu:                120.000 đồng
Phần bên chi trả đã xác nhận chịu:    180.000 đồng
Đã thu từ người bệnh:                120.000 đồng
Còn phải thu người bệnh:                   0 đồng
Còn chờ thu từ bên chi trả:           180.000 đồng
```

Khi hợp nhất hồ sơ, các con số trên không thay đổi. Không xuất thêm phiếu thu vì hệ thống tìm thấy một hồ sơ chính và không ghi nhận 180.000 đồng là tiền đã thu.

Nếu thực tế quyền lợi chưa được xác nhận, phải hiển thị trạng thái chờ và tuân theo chính sách thu/tạm ứng của cơ sở. Không dùng phép tính ví dụ để mặc định bên chi trả sẽ thanh toán. Mỗi thay đổi phân bổ phí về sau cần có lý do, người duyệt và chứng từ điều chỉnh phù hợp.

Nếu dịch vụ này được đề nghị hủy sau thu tiền, yêu cầu hủy dịch vụ và yêu cầu hoàn tiền vẫn là hai bước có kiểm soát. Chỉ sau khi đủ điều kiện và được duyệt mới điều chỉnh khoản người bệnh chịu, khoản bên chi trả chịu và thực hiện hoàn theo quy trình. Phải tra được phiếu thu gốc qua cả mã tạm lẫn mã chính để tránh hoàn hai lần.

## 9. Nhật ký, sai sót và khôi phục liên kết

Hợp nhất nhầm có thể làm dữ liệu của hai người xuất hiện trong cùng một hồ sơ. Vì vậy khả năng giải trình cần được thiết kế từ đầu, không đợi có sự cố mới bổ sung.

Một bản ghi kiểm toán hợp nhất nên thể hiện:

- Mã yêu cầu và mã thực thi; nguồn, đích và phiên bản trạng thái trước chuyển đổi.
- Người đề nghị, người thẩm định, người phê duyệt, tài khoản thực thi và thời điểm từng bước.
- Căn cứ kết luận cùng người, tham chiếu chứng cứ và cách xử lý các mâu thuẫn.
- Các trường thay đổi, giá trị trước/sau trong phạm vi được phép lưu và nguồn được chọn.
- Danh sách hoặc tham chiếu danh sách lượt, chỉ định, kết quả, chứng từ bị tác động liên kết.
- Các hệ thống đã nhận thay đổi, trạng thái xác nhận, lỗi và lần xử lý lại.
- Kết quả kiểm tra sau thực thi và các tồn đọng được phân công.

Nhật ký phải được bảo vệ khỏi sửa/xóa bởi người thực hiện nghiệp vụ thông thường. Giới hạn người xem và thời gian lưu theo chính sách; không ghi dữ liệu nhạy cảm quá mức cần thiết.

Khi phát hiện nghi hợp nhất nhầm:

1. Ghi nhận vụ việc, mã yêu cầu hợp nhất và phạm vi nghi bị ảnh hưởng.
2. Áp dụng kiểm soát tạm thời đã được phê duyệt cho việc xem, ghi và phát hành dữ liệu có nguy cơ gắn sai; không tự xóa dữ liệu.
3. Xác minh lại danh tính và rà soát những giao dịch phát sinh cả trước lẫn sau hợp nhất.
4. Người có thẩm quyền quyết định phương án tách hoặc khôi phục liên kết theo từng đối tượng.
5. Đối soát lại các hệ thống nhận, quyền truy cập và tài chính; xử lý tài liệu đã phát hành bằng cơ chế điều chỉnh có lưu vết.
6. Chỉ đóng vụ việc khi có bằng chứng kiểm tra và người chịu trách nhiệm chấp nhận kết quả.

Không coi “hoàn tác hợp nhất” là một nút đổi ngược mã nguồn–đích. Sau hợp nhất có thể đã phát sinh lượt mới, chứng từ hoặc kết quả gửi ra ngoài. Những dữ liệu này phải được xác định thuộc người nào bằng quy trình thẩm định, không được chia lại máy móc.

## 10. Sản phẩm mẫu: xác minh và hợp nhất hồ sơ tạm tại quầy

### 10.1. Dữ kiện

Tất cả mã và thông tin dưới đây là giả lập, chỉ phục vụ kiểm chứng nghiệp vụ tại một cơ sở giả định. Các ca kiểm thử ở mục 11 độc lập, không cộng dồn số tiền hoặc trạng thái từ ca trước.

Ngày `15/10/2028`, nhân viên `NV-DEMO-TN1` tiếp nhận người có nhãn học tập `NGUOI-DEMO-A`. Người này có lịch hẹn `HEN-DEMO-081` cho dịch vụ tiếp nhận `DV-DEMO-TIEPNHAN` tại điểm `Q-DEMO-01`, khung `08:00–08:15`. Lịch hẹn đang gắn với hồ sơ tạm `NB-TMP-DEMO-008`. Do chưa đủ căn cứ lúc đặt lịch, hồ sơ mang trạng thái `CHUA_XAC_MINH`.

Tra cứu cho thấy hai ứng viên:

| Thuộc tính | Hồ sơ tạm | Ứng viên 1 | Ứng viên 2 |
|---|---|---|---|
| Mã | `NB-TMP-DEMO-008` | `NB-MAIN-DEMO-032` | `NB-MAIN-DEMO-057` |
| Nhãn người trong bộ dữ liệu học tập | `NGUOI-DEMO-A` | Chưa kết luận ở thời điểm tìm kiếm | Chưa kết luận ở thời điểm tìm kiếm |
| Thông tin liên hệ khai báo | `LIENHE-DEMO-A` | `LIENHE-DEMO-A` | `LIENHE-DEMO-A` |
| Dữ kiện định danh bắt buộc theo quy trình giả định | Chưa đủ | Cần đối chiếu | Cần đối chiếu |
| Nguồn thông tin liên hệ | Kênh đặt lịch | Lần tiếp nhận trước | Do người đại diện cung cấp |

Thông tin liên hệ giống nhau có thể là đầu mối chung. Không ứng viên nào được chọn chỉ từ bảng này.

Trong lúc xác minh, theo quy trình tiếp nhận được phép của cơ sở, đã có lượt `LK-DEMO-081` và chỉ định `CD-DEMO-081` dưới mã tạm. Các liên kết này phải giữ được nguồn gốc. Một yêu cầu hợp nhất chưa có phê duyệt không được làm đổi đích của các đối tượng.

Sau đó, người xác minh `NV-DEMO-XM1` hoàn thành đối chiếu theo bộ căn cứ giả định `BC-DEMO-081`. Kết luận đã được ghi nhận là: hồ sơ tạm và `NB-MAIN-DEMO-032` cùng một người; `NB-MAIN-DEMO-057` là người khác có chung đầu mối liên hệ. Đây là dữ kiện được cung cấp của bài tập, không phải kết luận suy ra từ việc trùng liên hệ.

### 10.2. Yêu cầu đối với sản phẩm

1. Thể hiện trạng thái hồ sơ tạm trước và sau khi có kết luận xác minh.
2. Có nội dung tối thiểu của đề nghị hợp nhất `HN-DEMO-081`.
3. Phân định dữ liệu giữ nguyên, liên kết thay đổi và quyết định nghiệp vụ riêng.
4. Nêu giới hạn quyền của nhân viên tiếp nhận trong mô hình minh họa.
5. Có nhánh xử lý khi căn cứ chưa đủ để phân biệt hai ứng viên.
6. Đưa ra bằng chứng đủ để tuyên bố hợp nhất hoàn tất.

### 10.3. Sản phẩm đầu ra hoàn chỉnh

Trước kết luận, hồ sơ ở trạng thái đang xác minh hoặc chờ bổ sung tùy bước thực tế, chưa được coi là chủ của ứng viên 1. Sau khi có đủ căn cứ, trạng thái xác minh là đã xác minh; nhưng mã nguồn chỉ chuyển sang vòng đời đã hợp nhất sau khi tác vụ hợp nhất hoàn tất. Hai thời điểm này khác nhau.

Đề nghị `HN-DEMO-081` có nguồn `NB-TMP-DEMO-008`, đích `NB-MAIN-DEMO-032`, căn cứ `BC-DEMO-081`, danh sách nghiệp vụ liên quan, các trường mâu thuẫn và cách giải quyết, người đề nghị và người phê duyệt. Phải nêu rõ ứng viên `NB-MAIN-DEMO-057` bị loại khỏi quyết định, không thay đổi dữ liệu của hồ sơ này.

Giữ mã `HEN-DEMO-081`, `LK-DEMO-081`, `CD-DEMO-081` và mã các chứng từ/kết quả nếu đã có. Cập nhật liên kết định danh theo thiết kế và lưu nguồn gốc. Không hợp nhất lượt, hủy lịch hoặc đổi nội dung kết quả chỉ vì hồ sơ người bệnh đã được hợp nhất.

Nhân viên tiếp nhận không tự phê duyệt hợp nhất ngoài quyền, không chỉnh kết quả chuyên môn và không thực hiện hoàn tiền chỉ bằng thao tác đổi mã hồ sơ. Nếu căn cứ chưa đủ, tiếp tục dùng mã tạm trong phạm vi được phép, chuyển xử lý và không chọn một ứng viên theo cảm tính.

Bằng chứng hoàn tất gồm trạng thái tác vụ, ánh xạ mã nguồn, đối soát các liên kết, tổng tiền, quyền truy cập và xác nhận của các hệ thống trong phạm vi hoàn tất. Nhật ký phải đủ để giải thích ai quyết định và vì sao.

Bảng dưới chốt một phương án đầu-cuối. **Giả định bổ sung của mẫu:** người phê duyệt là `NV-DEMO-PD1`, khác người đề nghị; giao dịch viện phí dùng đúng số liệu của `CD-DEMO-081` và `PT-DEMO-081` tại mục 8. Phạm vi hoàn tất gồm trung tâm, hệ thống kết quả và viện phí; đây là tên vai trò hệ thống, không phải sản phẩm thực. Chưa có yêu cầu điều chỉnh kết quả hoặc hủy dịch vụ trong kịch bản này.

| Thành phần bàn giao | Giá trị/kết quả được chấp nhận |
|---|---|
| Tiếp nhận ban đầu | `NB-TMP-DEMO-008` ở `CHUA_XAC_MINH`; giữ nguyên `HEN-DEMO-081`, `LK-DEMO-081`, `CD-DEMO-081` theo phạm vi được phép |
| Kết luận xác minh | `NV-DEMO-XM1` ghi `BC-DEMO-081`: cùng người với `NB-MAIN-DEMO-032`; loại `NB-MAIN-DEMO-057`, không sửa hồ sơ bị loại |
| Đề nghị và phê duyệt | `HN-DEMO-081`: nguồn `NB-TMP-DEMO-008`, đích `NB-MAIN-DEMO-032`; `NV-DEMO-TN1` đề nghị, `NV-DEMO-PD1` duyệt; tham chiếu căn cứ và danh sách liên kết đã đối chiếu |
| Trường nhân khẩu học | Mẫu không đưa ra trường mâu thuẫn còn tồn đọng sau thẩm định; nếu phát hiện mâu thuẫn mới phải dừng và bổ sung quyết định, không để bản ghi mới nhất tự thắng |
| Kết quả thực thi trung tâm | Mã tạm thành `DA_HOP_NHAT`, phân giải đến mã chính; các mã lịch, lượt, chỉ định và phiếu thu giữ nguyên; nguồn gốc và nhật ký vẫn tra được theo quyền |
| Đối soát viện phí | Giá 300.000 đồng, người bệnh chịu 120.000 đồng, bên chi trả đã xác nhận chịu 180.000 đồng; đã thu 120.000, đã hoàn 0; còn thu người bệnh 0, chờ thu bên chi trả 180.000 đồng. Không sinh phiếu thu/hoàn mới |
| Đối soát quyền | Nhân viên tiếp nhận không được mở nội dung kết quả để xác minh; quyền của người đại diện được xét lại, không cộng dồn quyền từ hai hồ sơ |
| Đồng bộ và kết thúc | Theo dõi xác nhận của hệ thống kết quả và viện phí bằng tham chiếu thông điệp; chỉ sau khi cả hai xác nhận và đối soát đạt mới ghi yêu cầu hoàn tất trong toàn bộ phạm vi cam kết |

**Tiêu chí chấp nhận để kiểm chứng sản phẩm mẫu:**

| Mã | Given – Khi đã có | When – Khi thực hiện | Then – Kết quả bắt buộc |
|---|---|---|---|
| AC-01 | Hai ứng viên chỉ trùng liên hệ, chưa có kết luận `BC-DEMO-081` | Nhân viên đề nghị chọn đích | Không thực thi hợp nhất; giữ mã tạm và chuyển xác minh vì liên hệ không đủ chứng minh cùng người |
| AC-02 | Đủ căn cứ, phê duyệt còn hiệu lực và danh sách tác động không đổi | Thực thi `HN-DEMO-081` | Chỉ nguồn đã duyệt phân giải đến `NB-MAIN-DEMO-032`; mã nghiệp vụ, tổng tiền và hồ sơ bị loại không đổi |
| AC-03 | `HN-DEMO-081` đã được thực thi | Gửi lại cùng mã yêu cầu | Trả trạng thái/kết quả đã có, không tạo hợp nhất mới, không nhân đôi lượt hoặc chứng từ |
| AC-04 | Trung tâm cập nhật xong nhưng hệ thống kết quả chưa xác nhận | Người dùng tra trạng thái | Hiển thị chờ đồng bộ trong phạm vi tương ứng; không tuyên bố hoàn tất toàn bộ, có người nhận xử lý lỗi |

### 10.4. Vì sao chọn thiết kế này và xử lý ngoại lệ

1. **Tách kết luận xác minh khỏi thực thi:** xác minh quyết định cùng người; phê duyệt kiểm soát phạm vi tác động. Do đó trạng thái `DA_XAC_MINH` không tự biến thành `DA_HOP_NHAT` khi chưa chạy tác vụ.
2. **Giữ mã nghiệp vụ và ánh xạ mã cũ:** giúp tra cứu được khoản thu và lượt phát sinh dưới mã tạm, đồng thời chặn tạo giao dịch độc lập trên mã nguồn đã hợp nhất. Đây là cách tránh mất lịch sử hoặc hoàn trùng qua hai mã người bệnh.
3. **Đối soát riêng quyền, tiền và hệ thống nhận:** cùng người không chứng minh người đại diện có quyền xem lịch sử, không xác nhận quyền lợi cho dịch vụ mới và không chứng minh mọi hệ thống đã nhận cập nhật.

**Ngoại lệ:** Nếu trước thực thi xuất hiện chỉ định mới dưới mã tạm ngoài danh sách được duyệt, giữ trạng thái chưa hoàn tất, lập chênh lệch và chuyển người có thẩm quyền đánh giá lại. Nếu căn cứ bị rút lại hoặc không còn đủ để phân biệt hai ứng viên, không thực thi; giữ mã tạm theo quy trình và ghi rõ người xử lý tiếp. Không chọn đích khác chỉ để tác vụ chạy thành công.

## 11. Các ca kiểm chứng có rủi ro cao

Mỗi ca dưới đây bắt đầu từ dữ kiện riêng được nêu trong ca. Các mã đều giả lập. Kết quả mong đợi là quy tắc vận hành, không phải chỉ kiểm tra thông báo trên giao diện.

### Ca A: Một người đặt trùng lịch bằng mã tạm và mã chính

**Đầu vào:** `HEN-DEMO-A1` gắn với mã tạm; `HEN-DEMO-A2` gắn với mã chính. Cả hai đều còn hiệu lực, cùng người đã được xác minh, cùng `DV-DEMO-TIEPNHAN`, cùng điểm `Q-DEMO-01` và cùng khung `08:00–08:15` ngày `15/10/2028`.

**Thao tác:** Hợp nhất định danh, rồi tra cứu lịch theo mã chính và thử gửi lại một yêu cầu đặt lịch cũ.

**Mong đợi:** Hai lịch cùng xuất hiện trong danh sách đối soát với cảnh báo nghi trùng. Nhân viên có quyền xác định lịch nào giữ/hủy theo quy trình, ghi lý do và giải phóng công suất khi hủy. Hợp nhất không tự tạo lịch thứ ba hoặc tự hủy lịch khi chưa có quyết định. Gửi lại cùng yêu cầu không phát sinh bản ghi mới.

Nếu hai lịch là hai dịch vụ khác nhau, không suy rằng mọi chồng lấn thời gian đều là lỗi. Cơ sở phải định nghĩa ràng buộc theo tài nguyên và luồng dịch vụ. Nếu chưa xác minh cùng người, chỉ đưa cảnh báo tiềm năng, không gộp hồ sơ để giải quyết một cảnh báo lịch hẹn.

### Ca B: Gộp đúng người nhưng không gộp lượt

**Đầu vào:** Hồ sơ tạm `NB-TMP-DEMO-B1` có lượt `LK-DEMO-B1`; hồ sơ chính `NB-MAIN-DEMO-B1` có lượt `LK-DEMO-B2`. Đã có căn cứ và phê duyệt cùng người. Mỗi lượt có chỉ định riêng, không có yêu cầu gộp lượt.

**Thao tác:** Thực thi hợp nhất `HN-DEMO-B1`, sau đó gửi lại đúng mã yêu cầu đó.

**Mong đợi:** Hồ sơ chính tra cứu được hai lượt, mỗi lượt giữ mã, thời điểm, chỉ định và lịch sử riêng. Mã tạm phân giải đến hồ sơ chính, không mở giao dịch mới độc lập. Lần gửi lại không nhân đôi lượt hoặc chạy một hợp nhất mới. Một hồ sơ khác chỉ trùng liên hệ không bị tác động.

**Kiểm tra âm:** Đổi căn cứ thành “chỉ trùng thông tin liên hệ”. Yêu cầu phải dừng ở thẩm định vì chưa đủ căn cứ, không được thực thi.

### Ca C: Hủy dịch vụ đã thu tiền sau khi hợp nhất

**Đầu vào:** Chỉ định `CD-DEMO-C1` chưa thực hiện, đủ điều kiện hủy theo chính sách giả định. Giá 300.000 đồng; đã có xác nhận giả lập bên chi trả chịu 180.000 đồng, người bệnh chịu 120.000 đồng. Phiếu thu `PT-DEMO-C1` đã thu người bệnh 120.000 đồng, chưa có hoàn tiền; bên chi trả chưa thanh toán. Hồ sơ tạm chứa giao dịch đã được hợp nhất đúng vào mã chính.

**Thao tác:** Nhân viên có thẩm quyền duyệt hủy toàn bộ dịch vụ và điều chỉnh toàn bộ phân bổ phí; thu ngân có quyền thực hiện hoàn tiền một lần sau khi đủ điều kiện. Sau đó một yêu cầu hoàn trùng được gửi qua mã tạm.

**Mong đợi:** Chỉ định chuyển trạng thái hủy có lý do; phiếu thu gốc vẫn còn. Chứng từ điều chỉnh đưa phần phải chịu của người bệnh từ 120.000 về 0 đồng và phần bên chi trả từ 180.000 về 0 đồng theo phạm vi giả định đã duyệt. Chứng từ hoàn ghi 120.000 đồng cho người bệnh và tham chiếu phiếu thu gốc. Tiền đã thu lũy kế 120.000, đã hoàn 120.000, thu ròng 0 đồng; không còn phải thu bên chi trả cho dịch vụ này. Yêu cầu hoàn trùng bị nhận diện hoặc trả về kết quả đã xử lý, không chi thêm 120.000 đồng.

Nếu chỉ mới đề nghị hủy mà chưa duyệt hoặc hoàn tiền chưa thành công, phải hiển thị đúng trạng thái đang chờ. Không ghi nhận đã hoàn chỉ vì chỉ định đã hủy. Ví dụ này không áp dụng nguyên trạng cho dịch vụ đã thực hiện hoặc đã được bên chi trả thanh toán; những trường hợp đó cần luồng đối soát riêng.

### Ca D: Điều chỉnh kết quả có lưu vết sau hợp nhất

**Đầu vào:** `KQ-DEMO-D1` phiên bản 1 đã phát hành cho `CD-DEMO-D1` dưới hồ sơ tạm; sau đó hồ sơ được hợp nhất đúng. Có yêu cầu điều chỉnh hợp lệ do người có quyền xử lý. Bài tập không cung cấp và không yêu cầu nội dung kết quả chuyên môn.

**Thao tác:** Thực hiện quy trình điều chỉnh kết quả sau hợp nhất.

**Mong đợi:** Bước hợp nhất chỉ thay đổi cách phân giải người bệnh, không tự sửa phiên bản 1. Quy trình điều chỉnh tạo phiên bản tiếp theo hoặc bản đính chính theo thiết kế được duyệt, lưu lý do, người thực hiện, người duyệt khi có yêu cầu, thời điểm và liên kết bản cũ–bản mới. Trạng thái bản nào còn hiệu lực phải rõ ràng; lịch sử bản 1 vẫn truy xuất được theo quyền. Liên kết chỉ định–kết quả giữ nguyên, không gán sang một chỉ định khác do trùng mã người bệnh. Các nơi đã nhận kết quả được cập nhật theo quy trình, có theo dõi tiếp nhận, không đánh dấu “đã nhận” chỉ vì thông điệp đã gửi.

Nếu phát hiện kết quả thực ra thuộc người khác, đây là sự cố gắn sai dữ liệu, không được giải quyết bằng việc sửa tên hiển thị. Phải dùng luồng xác minh và khôi phục liên kết với thẩm quyền thích hợp.

### Ca E: Lỗi đồng bộ giữa chừng và thao tác đang mở

**Đầu vào:** Trung tâm đã cập nhật mã hồ sơ, một hệ thống kết quả chưa xác nhận thông điệp `MSG-DEMO-E1`. Nhân viên vẫn đang mở màn hình chỉ định bằng mã tạm từ trước lúc hợp nhất.

**Thao tác:** Nhân viên gửi lưu; tác vụ đồng bộ thử lại cùng thông điệp.

**Mong đợi:** Việc lưu được chuyển đến đúng định danh hiệu lực hoặc bị yêu cầu tải lại có giải thích theo thiết kế; không lưu thành hồ sơ người khác và không âm thầm mất thao tác. Thông điệp gửi lại được xử lý chống trùng. Màn hình giám sát vẫn thể hiện hệ thống đích chờ xác nhận cho đến khi có bằng chứng hoàn tất. Không đổi trạng thái về thành công chỉ để xóa cảnh báo.

## 12. Những câu hỏi phải chốt với cơ sở y tế

Các câu hỏi dưới đây tập trung vào quyết định đặc thù của hồ sơ tạm, không thay thế quy trình phân tích nghiệp vụ tổng quát:

- Những tình huống nào được cấp mã tạm, ai được tạo và có nghiệp vụ nào chưa được phép mở trước xác minh?
- Cơ sở chấp nhận những nguồn căn cứ nào, cần mức xác minh nào cho từng trường hợp và xử lý người chưa đủ thông tin ra sao?
- Tra cứu bao phủ một cơ sở hay nhiều đơn vị; khi không kết nối được trung tâm có thông báo và cơ chế mã tạm nào?
- Ai sở hữu danh sách hồ sơ chờ xác minh, thời hạn nội bộ và cơ chế xử lý quá hạn là gì?
- Hồ sơ tạm được chuyển loại hay ánh xạ sang mã chính mới nếu xác minh là người mới?
- Ai chọn hồ sơ đích, ai phê duyệt; tình huống nào bắt buộc người đề nghị và người duyệt khác nhau?
- Các lượt đang mở và tài liệu đã phát hành được xử lý thế nào; hệ thống nào phải xác nhận cập nhật?
- Quyền của người đại diện và tài khoản cổng người bệnh được kiểm tra lại ra sao để không lộ lịch sử sau hợp nhất?
- Khi bên chi trả chưa xác nhận, phần phí được thể hiện thế nào; ai được điều chỉnh và ai chịu trách nhiệm đối soát chênh lệch?
- Có thể khôi phục liên kết sau hợp nhất nhầm ở mức nào; ai quyết định, kiểm tra thế nào và xử lý thông tin đã gửi ra ngoài ra sao?

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Hợp nhất tự động vì cùng tên hoặc thông tin liên hệ | Nhầm dấu hiệu tìm kiếm với căn cứ kết luận; dữ liệu hai người có thể bị trộn | Sai: cùng `LIENHE-DEMO-A` là cùng người → Đúng: chỉ xếp ứng viên; đối chiếu căn cứ được chấp nhận, ghi kết luận và phê duyệt trước thực thi |
| Đánh dấu mã tạm đã hợp nhất ngay khi xác minh xong | Trộn trạng thái danh tính và trạng thái tác vụ; liên kết có thể chưa được chuyển hoặc đối soát | Giữ hai trạng thái riêng; `DA_XAC_MINH` chưa đủ để đặt `DA_HOP_NHAT`. Chỉ chuyển vòng đời nguồn sau kiểm tra hoàn tất theo phạm vi đã định |
| Gộp luôn hai lượt hoặc xóa lịch hẹn nghi trùng | Cho rằng hợp nhất người bệnh cũng hợp nhất mọi giao dịch; mất lịch sử, sai công suất | Giữ từng mã lượt/lịch; lập cảnh báo và quyết định giữ/hủy lịch riêng có lý do, quyền và cập nhật công suất |
| Cộng mọi số dư rồi ghi phần bên chi trả là tiền đã thu | Lẫn nghĩa vụ, khoản chờ xác nhận và dòng tiền; dễ thu thiếu hoặc hoàn vượt | Đối soát theo chỉ định và chứng từ: phần mỗi bên chịu, đã thu, đã hoàn và còn phải thu; không đổi các khoản chỉ vì đổi mã hồ sơ |
| Ghi đồng bộ thành công ngay khi thông điệp đã gửi | Nhầm gửi với nhận/xử lý; hệ thống đích có thể còn giữ mã cũ | Theo dõi mã thông điệp, xác nhận và kết quả đối soát từng nơi; thiếu xác nhận thì để chờ, có người xử lý và thử lại chống trùng |
| Cộng dồn quyền tài khoản đại diện từ mã tạm sang mã chính | Dùng quyền trên một hồ sơ làm bằng chứng được xem toàn bộ lịch sử | Rà quan hệ đại diện, phạm vi và hiệu lực ủy quyền; chỉ cấp quyền đã được xác minh, thử cả trường hợp được xem và bị từ chối |
| Sửa đè kết quả đã phát hành cho khớp hồ sơ chính | Lẫn đổi liên kết định danh với điều chỉnh nội dung; mất phiên bản gốc và người chịu trách nhiệm | Hợp nhất không sửa nội dung kết quả; điều chỉnh theo luồng riêng có bản cũ–mới, lý do, người xử lý, thời điểm và theo dõi các nơi đã nhận |

## Bài thực hành

Các bài độc lập, dùng mã và số tiền giả lập. Không cộng dồn dữ liệu giữa các bài; không bổ sung thông tin người bệnh thực hoặc nội dung chẩn đoán, điều trị.

### Bài 1. Phân loại trạng thái khi chưa đủ căn cứ

**Đầu vào:** `NB-TMP-DEMO-P1` có lịch `HEN-DEMO-P1`, chưa mở lượt; ngày sinh chưa biết, liên hệ khai báo `LIENHE-DEMO-P1` chưa xác minh. Tìm được `NB-MAIN-DEMO-P1` có cùng liên hệ nhưng không có căn cứ khác. Nhóm `XM-DEMO-P1` đã bắt đầu đối chiếu và hiện đang chờ bổ sung thông tin. Chưa có phê duyệt hợp nhất.

**Đầu ra cần nộp:** Bảng gồm trạng thái xác minh hiện tại, trạng thái của hai trường dữ liệu, đối tượng nghiệp vụ đã/chưa tồn tại và hành động tiếp theo có người phụ trách. Nêu rõ có được chọn mã chính hoặc chuyển mã tạm thành `DA_HOP_NHAT` hay không.

### Bài 2. Kiểm chứng lịch trùng sau hợp nhất

**Đầu vào:** `NB-TMP-DEMO-P2` và `NB-MAIN-DEMO-P2` đã được xác minh cùng người, hợp nhất được duyệt và thực thi. Hai lịch `HEN-DEMO-P2A` và `HEN-DEMO-P2B` đều còn hiệu lực, cùng dịch vụ `DV-DEMO-TIEPNHAN`, điểm `Q-DEMO-P2`, khung `09:00–09:15` ngày `20/10/2028`. Mỗi lịch có một lượt riêng `LK-DEMO-P2A`, `LK-DEMO-P2B`. Chưa có quyết định hủy lịch hoặc gộp lượt. Yêu cầu đặt `HEN-DEMO-P2A` được gửi lại với đúng mã yêu cầu cũ.

**Đầu ra cần nộp:** Ba tiêu chí Given–When–Then lần lượt kiểm tra tra cứu qua mã tạm/mã chính, gửi lại yêu cầu đặt lịch và giới hạn của hợp nhất đối với lịch/lượt. Chỉ ra việc cần người có quyền quyết định trước khi giải phóng công suất.

### Bài 3. Hủy dịch vụ đã thu tiền nhưng chưa hoàn

**Đầu vào:** Hồ sơ chứa `CD-DEMO-P3` đã được hợp nhất đúng. Dịch vụ chưa thực hiện, giá 500.000 đồng; xác nhận giả lập cho đúng dịch vụ quy định người bệnh chịu 200.000 đồng, bên chi trả chịu 300.000 đồng. `PT-DEMO-P3` đã thu người bệnh 200.000 đồng, bên chi trả chưa thanh toán. Người có quyền đã duyệt hủy toàn bộ và chứng từ điều chỉnh đã đưa phần phải chịu của cả hai bên về 0. Yêu cầu hoàn `HT-DEMO-P3` đang chờ thực hiện; sau đó được thực hiện thành công một lần rồi được gửi lại qua mã tạm.

**Đầu ra cần nộp:** Bảng ba thời điểm: trước hủy, sau điều chỉnh nhưng chưa hoàn, sau hoàn thành công. Mỗi dòng có giá gốc, phân bổ phải chịu hiện hành của từng bên, tiền thu lũy kế, tiền hoàn lũy kế, thu ròng, phần còn thu từ bên chi trả và khoản phải hoàn người bệnh còn treo. Nêu kết quả của yêu cầu hoàn gửi lại và chứng từ phải được giữ.

### Bài 4. Nghiệm thu đồng bộ, kết quả và quyền đại diện

**Đầu vào:** `HN-DEMO-P4` đã được duyệt đúng nguồn `NB-TMP-DEMO-P4`, đích `NB-MAIN-DEMO-P4`, căn cứ còn hiệu lực. Trung tâm đã cập nhật; viện phí xác nhận không đổi số tiền; hệ thống kết quả chưa xác nhận `MSG-DEMO-P4`. Kết quả `KQ-DEMO-P4` phiên bản 1 thuộc `CD-DEMO-P4` đã phát hành trước hợp nhất. Có yêu cầu điều chỉnh hợp lệ, đã được cấp có thẩm quyền duyệt, nhưng chưa thực hiện. Tài khoản đại diện `DD-DEMO-P4` trước đây chỉ được xem lịch hẹn trên hồ sơ tạm; chưa được cấp quyền xem lịch sử của mã chính. Một màn hình chỉ định vẫn mở bằng mã tạm.

**Đầu ra cần nộp:** Kế hoạch nghiệm thu gồm: trạng thái hoàn tất được phép hiển thị; cách xử lý lưu từ màn hình cũ; đầu ra của quy trình điều chỉnh kết quả và thông báo nơi đã nhận; hai kiểm tra quyền cho tài khoản đại diện. Viết thêm hai tiêu chí chấp nhận để không công bố hoàn tất sớm và không sửa đè phiên bản 1.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Nội dung | Kết quả gợi ý |
|---|---|
| Trạng thái xác minh | `CHO_BO_SUNG` theo nhãn trạng thái nội bộ, vì đã bắt đầu xác minh nhưng hiện thiếu căn cứ để kết luận |
| Ngày sinh | Chưa biết; không điền ngày giả hoặc sao chép từ ứng viên |
| Thông tin liên hệ | Đã khai báo nhưng chưa xác minh; trùng liên hệ chỉ là tín hiệu tìm kiếm |
| Đối tượng | Có hồ sơ tạm và lịch hẹn; chưa có lượt, nên không suy ra đã tiếp nhận khám hoặc đã có chỉ định |
| Hành động tiếp | Giữ mã tạm, ghi phần cần bổ sung và thời hạn nội bộ, giao `XM-DEMO-P1` theo dõi; không chọn mã chính hoặc đặt `DA_HOP_NHAT` khi chưa đủ căn cứ và phê duyệt |

Tách các trạng thái này giúp tránh dùng một lịch hẹn hoặc một kênh liên hệ như bằng chứng cho toàn bộ danh tính.

**Bài 2.**

1. **Given** hợp nhất đã thực thi, **When** tìm bằng mã tạm hoặc chính, **Then** phân giải đến cùng hồ sơ hiệu lực, thấy đủ hai lịch và hai lượt theo quyền; mã tạm vẫn cho biết nguồn gốc. Không được mất một lịch vì kết quả tìm kiếm bị khử trùng sai.
2. **Given** yêu cầu đặt lịch cũ đã có kết quả, **When** gửi lại đúng mã yêu cầu, **Then** trả cùng lịch `HEN-DEMO-P2A`, không tạo lịch thứ ba hoặc lượt thứ ba. Định danh người bệnh thay đổi không làm yêu cầu cũ trở thành một yêu cầu mới.
3. **Given** hai lịch nghi trùng nhưng chưa có quyết định riêng, **When** hoàn tất hợp nhất, **Then** giữ hai mã lịch và hai mã lượt, đưa cảnh báo đối soát, không tự hủy/gộp. Người có quyền phải quyết định giữ/hủy lịch, ghi lý do và kiểm tra tác động đến từng lượt trước khi cập nhật công suất.

**Bài 3.** Đơn vị: đồng. “Giá gốc” giữ để truy vết, không có nghĩa dịch vụ đã hủy vẫn còn phải thu bằng giá gốc.

| Thời điểm | Giá gốc | Người bệnh chịu | Bên chi trả chịu | Đã thu người bệnh | Đã hoàn | Thu ròng | Còn thu bên chi trả | Phải hoàn người bệnh còn treo |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Trước hủy | 500.000 | 200.000 | 300.000 | 200.000 | 0 | 200.000 | 300.000 | 0 |
| Đã điều chỉnh, chưa hoàn | 500.000 | 0 | 0 | 200.000 | 0 | 200.000 | 0 | 200.000 |
| Hoàn thành công một lần | 500.000 | 0 | 0 | 200.000 | 200.000 | 0 | 0 | 0 |

Yêu cầu gửi lại phải được nhận diện theo `HT-DEMO-P3` và giao dịch gốc, trả kết quả đã thực hiện hoặc chặn trùng, không chi thêm 200.000 đồng. Giữ `PT-DEMO-P3`, phê duyệt hủy, chứng từ điều chỉnh và chứng từ hoàn liên kết với nhau, tra được qua cả mã tạm lẫn mã chính. Sau điều chỉnh nhưng trước hoàn, nghĩa vụ dịch vụ bằng 0 nhưng tiền vẫn chưa trả lại, nên không được báo “đã hoàn”.

**Bài 4.**

- Hiển thị “trung tâm đã cập nhật, chờ đồng bộ hệ thống kết quả”, kèm người xử lý và trạng thái `MSG-DEMO-P4`; không tuyên bố hoàn tất toàn bộ. Phê duyệt đúng không thay thế xác nhận của hệ thống nhận.
- Khi lưu màn hình cũ, kiểm tra lại phiên bản và phân giải mã tạm về hồ sơ chính; hoặc yêu cầu tải lại có giải thích và bảo toàn thao tác chưa lưu theo thiết kế. Không mở lại mã tạm như người độc lập hoặc âm thầm mất chỉ định.
- Quy trình điều chỉnh tạo phiên bản tiếp theo/bản đính chính được duyệt, giữ bản 1 theo quyền, liên kết bản cũ–mới và `CD-DEMO-P4`, ghi lý do, người thực hiện/duyệt, thời điểm, trạng thái hiệu lực. Theo dõi xác nhận của những nơi đã nhận kết quả; không tự đánh dấu đã nhận khi mới gửi.
- Kiểm tra dương: `DD-DEMO-P4` chỉ xem được đúng phạm vi lịch hẹn mà quyền hợp lệ còn cho phép sau rà soát. Kiểm tra âm: yêu cầu xem lịch sử hoặc kết quả của mã chính bị từ chối và được ghi nhận phù hợp chính sách. Nếu phạm vi quyền cũ không còn được xác nhận, giữ chờ xác minh thay vì tự cấp thêm.
- **AC-01:** Given hệ thống kết quả chưa xác nhận, When yêu cầu nghiệm thu toàn bộ, Then không đạt, còn mục chờ đối soát có chủ sở hữu. **AC-02:** Given bản 1 đã phát hành và có điều chỉnh được duyệt, When thực hiện điều chỉnh, Then bản 1 vẫn truy vết được và có bản tiếp theo/bản đính chính liên kết, không sửa đè âm thầm. Hai tiêu chí chặn việc đồng nhất “đổi mã”, “đã đồng bộ” và “đã điều chỉnh kết quả”.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã hồ sơ tạm phải duy nhất và không được dùng lại cho người khác sau hợp nhất?
2. Điểm giống nhau do phần mềm chấm có thay thế kết luận xác minh không? Vì sao?
3. `DA_XAC_MINH` và `DA_HOP_NHAT` khác nhau ở quyết định nghiệp vụ nào?
4. Vì sao hợp nhất hồ sơ không tự xác nhận bên chi trả sẽ thanh toán một dịch vụ mới?
5. Điều gì xảy ra nếu chỉ sửa tên hiển thị khi nghi một kết quả thực ra thuộc người khác?
6. Vì sao một nhật ký hợp nhất và một xác nhận gửi thông điệp thành công chưa đủ để khẳng định toàn bộ hệ thống đã nhất quán?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mã cũ vẫn được chứng từ, thông điệp và lịch sử tham chiếu. Dùng lại cho người khác có thể đưa giao dịch cũ sang sai người; mã nguồn phải tiếp tục phân giải đến đúng hồ sơ hiệu lực theo quyền.
2. Không. Điểm giống nhau chỉ ưu tiên ứng viên tra cứu, có thể tăng vì thông tin liên hệ chung hoặc dữ liệu nhập sai; phải dùng căn cứ và quy trình thẩm định đã được cơ sở chấp nhận.
3. `DA_XAC_MINH` nói về kết luận danh tính; `DA_HOP_NHAT` nói về vòng đời mã nguồn sau tác vụ hợp nhất và kiểm tra hoàn tất theo phạm vi định trước. Giữa hai bước còn phê duyệt, thực thi và đối soát.
4. Quyền lợi phụ thuộc dịch vụ, lượt, thời điểm và xác nhận của bên chi trả, không chỉ danh tính. Tìm được hồ sơ chính không chứng minh một quyền lợi cũ còn áp dụng hay tiền đã được chuyển.
5. Liên kết người–chỉ định–kết quả vẫn có thể sai dù tên hiển thị có vẻ đúng, tiếp tục gây lộ hoặc gắn nhầm dữ liệu. Cần luồng sự cố xác minh và khôi phục liên kết theo thẩm quyền, giữ bằng chứng và xử lý các nơi đã nhận.
6. Nhật ký chứng minh hành động đã được ghi, còn gửi thành công chỉ chứng minh một chặng truyền. Phải có xác nhận/kết quả đối soát của từng hệ thống trong phạm vi cam kết và xử lý chênh lệch mới kết luận nhất quán trong phạm vi đó.

</details>

## Checklist nghiệm thu

- [ ] Mỗi mã tạm gắn đúng một người đang được tiếp nhận, không chứa thông tin nhạy cảm và không được cấp lại cho người khác.
- [ ] Trạng thái chưa biết, khai báo chưa xác minh, đã xác minh và có mâu thuẫn của từng trường hiển thị được, không điền giá trị giả để vượt kiểm tra.
- [ ] Quy tắc tạo tạm có lý do, phạm vi nghiệp vụ được phép, người xử lý tiếp và thời hạn theo dõi rõ ràng.
- [ ] Yêu cầu hợp nhất có nguồn–đích, căn cứ, thẩm quyền phê duyệt và xử lý mâu thuẫn; kiểm tra âm “chỉ trùng liên hệ” không được thực thi.
- [ ] Mã tạm sau hợp nhất phân giải đúng mã chính, không tạo vòng ánh xạ và không mở giao dịch mới độc lập trên nguồn cũ.
- [ ] Tập mã lịch, lượt, chỉ định, kết quả và chứng từ trước/sau được đối chiếu; lịch nghi trùng được quyết định riêng, không gộp lượt ngầm.
- [ ] Gửi lại yêu cầu tạo hồ sơ, đặt lịch, hợp nhất hoặc hoàn tiền qua mã cũ/mới không nhân đôi đối tượng hay tiền chi.
- [ ] Phần người bệnh chịu, bên chi trả chịu, tiền đã thu, đã hoàn và khoản còn treo khớp chứng từ; hủy dịch vụ không tự báo hoàn thành công.
- [ ] Nhân viên, tài khoản tích hợp và người đại diện chỉ truy cập đúng phạm vi; kiểm tra quyền bị từ chối không lộ nội dung ứng viên hoặc lịch sử mã chính.
- [ ] Điều chỉnh kết quả giữ bản đã phát hành, quan hệ chỉ định–kết quả, lý do và dấu vết bản cũ–mới; nghi sai người đi theo luồng sự cố riêng.
- [ ] Màn hình mở trước chuyển đổi, tác vụ thử lại và hệ thống nhận chưa xác nhận được kiểm thử; trạng thái hoàn tất phản ánh đúng phạm vi đã đối soát.
- [ ] Nhật ký đủ người quyết định, căn cứ, thời điểm, tác động và bằng chứng kiểm tra; người làm nghiệp vụ thông thường không sửa/xóa được dấu vết.

## Kết luận

Hồ sơ tạm tạo một điểm bắt đầu có kiểm soát khi chưa xác định chắc danh tính. Xác minh xác định người đang được tiếp nhận là ai; phê duyệt quyết định có hợp nhất hay không; tác vụ hợp nhất quản lý thay đổi định danh và liên kết. Ba việc này không được nhập thành một nút bấm.

Quy tắc cốt lõi là **không chọn nhầm người, không mất nguồn gốc và không để đổi mã hồ sơ làm thay đổi ngầm nghiệp vụ**. Sau hợp nhất, lịch hẹn, lượt khám, chỉ định, kết quả và chứng từ vẫn phải truy vết riêng; quyền xem và phần viện phí từng bên chịu phải được đối soát, không suy diễn từ việc hai hồ sơ đã được xác nhận cùng người.

## Tài liệu tham khảo

Các tài liệu sau là nguồn chính thức về mô hình thông tin và trao đổi dữ liệu, không phải quy định về giấy tờ xác minh hay mức hưởng bảo hiểm tại Việt Nam. Quy tắc phê duyệt, quyền xem và đối soát trong bài là thiết kế nghiệp vụ minh họa cần được cơ sở chốt riêng.

1. [HL7 FHIR R4 v4.0.1 – Patient](https://hl7.org/fhir/R4/patient.html)  
   Tra mục “Patient ids and Patient resource ids” và “Duplicate Patient records” để phân biệt mã nghiệp vụ, định danh tài nguyên và liên kết `replaced-by`/`replaces` giữa các bản ghi cùng người.
2. [IHE Patient Master Identity Registry – Volume 1, v1.6.0](https://profiles.ihe.net/ITI/PMIR/volume-1.html)  
   Tra phần tổng quan, vai trò nguồn/nhận định danh và các tình huống hợp nhất để phân định trách nhiệm xác định độ chính xác và truyền thay đổi; tài liệu không tự quyết định cách xử lý mọi tham chiếu nghiệp vụ liên quan.
3. [HL7 FHIR R4 v4.0.1 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html)  
   Tra phạm vi nhật ký bảo mật và các trường hành động, tác nhân, thời điểm, kết quả, đối tượng; dùng đối chiếu yêu cầu bảo vệ dấu vết và hạn chế truy cập nhật ký khi xác minh/hợp nhất hồ sơ.
