# Thiết kế điểm quyết định, quyền phê duyệt và cơ chế kiểm soát

Một quy trình To-Be cần làm rõ không chỉ công việc đi theo đường nào mà còn điều kiện nào cho phép đi tiếp, ai có quyền thực hiện thao tác và bằng chứng nào chứng minh quyết định được tạo đúng. Nếu chỉ vẽ một ô “Phê duyệt”, người đọc có thể hiểu khác nhau về kiểm tra đầu vào, chọn cấp, phân công và chấp thuận cuối cùng.

BA cần tách các loại quyết định đó trước khi thiết kế kiểm soát. Quy tắc chọn cấp không tự xác định người dùng cụ thể; việc được phân công không tự tạo quyền duyệt; người đúng cấp cũng chưa thể xử lý một phiếu chưa đủ điều kiện.

Bài học dùng quy trình phân luồng phiếu giả lập. Các trường dữ liệu, cơ chế ghi nhận và kiểm soát kỹ thuật được đề xuất để minh họa thiết kế, không phải mô tả hệ thống hoặc chính sách có sẵn của một tổ chức.

## 1. Phân biệt các câu hỏi quyết định

| Câu hỏi | Loại quyết định | Kết quả có thể cần biểu diễn |
|---|---|---|
| Số tiền có đạt điều kiện đầu vào không? | Tính hợp lệ | Đạt hoặc không đạt điều kiện số nguyên dương |
| Hồ sơ đã đủ để chọn cấp chưa? | Điều kiện tiếp tục | Đủ, thiếu hoặc chưa xác minh được |
| Cấp nào có thẩm quyền theo quy tắc? | Xác định cấp duyệt | Trưởng bộ phận hoặc giám đốc trong miền đủ điều kiện |
| Người dùng nào phù hợp với cấp và phạm vi đó? | Ánh xạ người thực hiện | Người được phân công theo dữ liệu tổ chức đã xác nhận |
| Người đang thao tác có quyền thực hiện lúc này không? | Cho phép thao tác | Cho phép hoặc không cho phép thao tác trong ngữ cảnh cụ thể |
| Phiếu được chấp thuận hay từ chối? | Quyết định nghiệp vụ cuối cùng | Theo tiêu chí duyệt thực tế, hiện chưa được cung cấp |

Các câu hỏi có liên hệ nhưng không đồng nghĩa. Ví dụ chọn đúng giám đốc cho phiếu đủ điều kiện 25 triệu chưa chứng minh một tài khoản bất kỳ mang nhãn “giám đốc” được quyền duyệt phiếu đó. Cần xác minh danh tính, vai trò và phạm vi áp dụng thực tế.

Ngược lại, không cho phép một người thao tác không đồng nghĩa phiếu bị từ chối về nghiệp vụ. Thiết kế cần phân biệt từ chối lệnh không đủ quyền với quyết định từ chối phiếu của người có thẩm quyền.

## 2. Bắt đầu từ quy tắc đã biết và khoảng trống cần xác nhận

Quy tắc tình huống giả lập:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng; giám đốc duyệt từ 20.000.000 đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, danh sách người dùng, phạm vi từng vai trò, quyền duyệt thay, cách xử lý vắng mặt, SLA hoặc tiêu chí chấp thuận cuối cùng.

Nên lập một bảng phân định:

| Nội dung | Đã có căn cứ trong bài | Còn cần làm rõ |
|---|---|---|
| Điều kiện tiền | Phải là số nguyên dương, kiểm tra đầu tiên | Cách tiếp nhận chuỗi/đơn vị khác; hành vi cụ thể khi không hợp lệ |
| Điều kiện chứng từ | Thiếu phải trả trước chọn cấp | Danh mục, nguồn xác minh và trách nhiệm kiểm tra |
| Ngưỡng | Dưới 20 triệu: trưởng bộ phận; từ 20 triệu: giám đốc | Cách quản lý phiên bản khi quy tắc thay đổi |
| Người thực hiện | Biết hai cấp theo ngưỡng | Ánh xạ người dùng, đơn vị, phạm vi và trạng thái có hiệu lực |
| Ngoại lệ quyền | Chưa có | Duyệt thay, ủy quyền, thay người và điều kiện áp dụng nếu có |
| Quyết định cuối | Chưa có tiêu chí | Điều kiện chấp thuận/từ chối và bằng chứng tương ứng |

Không mặc định giám đốc được duyệt mọi phiếu dưới 20 triệu chỉ vì chức danh cao hơn. Quy tắc bài tập phân cấp theo ngưỡng; khả năng thay thế hoặc bao phủ quyền khác phải được xác nhận riêng.

Cũng không tự thêm quy định người tạo không được duyệt, hai người phải cùng duyệt hoặc quá một số ngày thì tự chuyển cấp. Những cơ chế đó có thể là câu hỏi khảo sát, chưa phải chính sách của tình huống.

## 3. Lập danh mục điểm quyết định trong To-Be

Mỗi điểm quyết định cần có điều kiện kích hoạt, đầu vào, kết quả, nguồn quy tắc và cách xử lý khi thiếu dữ liệu.

| Mã | Điểm quyết định | Đầu vào chính | Đầu ra | Điều kiện được đánh giá |
|---|---|---|---|---|
| D1 | Số tiền hợp lệ? | Giá trị tiền và đơn vị đã được hiểu đúng | Hợp lệ/không hợp lệ/chưa đọc được theo đặc tả | Khi tiếp nhận lượt, trước các bước sau |
| D2 | Đủ chứng từ? | Hồ sơ và danh mục áp dụng đã xác nhận | Đủ/thiếu/chưa xác minh | Chỉ sau D1 hợp lệ |
| D3 | Cấp có thẩm quyền? | Số tiền hợp lệ và kết quả đủ chứng từ | Trưởng bộ phận/giám đốc | Chỉ sau D1 và D2 đạt |
| D4 | Người nào được phân công? | Cấp yêu cầu và dữ liệu tổ chức phù hợp | Người/nhóm nhận việc theo quy định | Sau D3, khi quy tắc ánh xạ được xác nhận |
| D5 | Cho phép thao tác duyệt? | Danh tính, quyền, phiếu, trạng thái và dữ liệu hiện hành | Cho phép/không cho phép thao tác | Tại lúc yêu cầu thao tác, theo chính sách được xác nhận |
| D6 | Chấp thuận hay từ chối phiếu? | Thông tin và tiêu chí duyệt thực tế | Kết quả nghiệp vụ | Chỉ khi người thực hiện có quyền và điều kiện nghiệp vụ đáp ứng |

D4–D6 chưa thể đặc tả đầy đủ chỉ từ ngưỡng tiền. BA có thể xác định chúng là điểm cần thiết trong phạm vi mở rộng nhưng phải ghi dữ liệu/chính sách còn thiếu, không điền một thuật toán phê duyệt tự động giả định như yêu cầu đã chốt.

Nếu phạm vi hiện tại chỉ là phân luồng, mô hình có thể kết thúc ở phân công và liên kết sang quy trình duyệt. Tên end cần là “Đã phân công”, không phải “Đã duyệt”.

## 4. Thiết kế logic có thứ tự và miền áp dụng rõ ràng

### 4.1. Kiểm tra tiền trước

Số tiền dương chưa đủ; còn phải là số nguyên. Các ví dụ 0, -1 hoặc 1,5 đồng không đạt điều kiện của bài. Ở đây 1,5 là giá trị số thập phân, chưa quy định cách hệ thống đọc một chuỗi nhập liệu.

Khi giá trị không đọc được, không tự chuyển thành 0 rồi tiếp tục hoặc chọn một cấp mặc định. Cần làm rõ phản hồi và trạng thái phù hợp. Điều chắc chắn từ quy tắc là không dùng nó như tiền hợp lệ để đi tới chọn cấp.

### 4.2. Phân biệt thiếu với chưa xác minh

“Thiếu chứng từ” là kết quả đã kiểm tra. “Không tra cứu được” hoặc “không có dữ liệu để xác nhận” là tình trạng chưa biết. Không biến lỗi tra cứu thành đủ chứng từ để giữ luồng chạy.

Nếu tiền hợp lệ và kết quả là thiếu, phải trả bổ sung trước D3. Nếu chưa xác minh, cần hành vi đã được xác nhận cho trạng thái đó; chưa đủ căn cứ chọn cấp.

### 4.3. Bảng ngưỡng chỉ dùng sau khi đủ điều kiện

| Điều kiện trước quyết định | Số tiền | Cấp yêu cầu |
|---|---:|---|
| Tiền là số nguyên dương, chứng từ đủ | < 20.000.000 đồng | Trưởng bộ phận |
| Tiền là số nguyên dương, chứng từ đủ | ≥ 20.000.000 đồng | Giám đốc |

Hai điều kiện tiền trong bảng không chồng lấn và bao phủ miền đầu vào hợp lệ. Không đưa số tiền sai vào nhánh “không dưới 20 triệu”, cũng không dùng bảng ngưỡng trước khi biết chứng từ đủ.

Nếu diễn đạt bằng DMN, cần giữ rõ các quyết định điều kiện đầu vào và miền áp dụng của quyết định cấp duyệt. Nếu diễn đạt bằng gateway trong BPMN, cần giữ cùng thứ tự. Việc tách quy tắc ra bảng không làm mất quan hệ điều khiển trong process.

## 5. Thể hiện trong mô hình BPMN

Một mô tả logic trước khi vẽ có thể là:

```text
Nhận lượt gửi phiếu
  → Kiểm tra số tiền
  → Tiền là số nguyên dương?
      Không: không đi tới chọn cấp; hành vi xử lý cần xác nhận
      Có: Kiểm tra chứng từ
          → Đủ chứng từ?
              Thiếu: Trả bổ sung trước chọn cấp
              Chưa xác minh: xử lý theo phương án cần xác nhận, chưa chọn cấp
              Đủ: Xác định cấp theo ngưỡng
                  → Phân công người phù hợp theo quy tắc ánh xạ
                  → Kết thúc đoạn phân luồng
```

Đây là mô tả logic, chưa phải sơ đồ BPMN thực thi. Tác vụ kiểm tra thực hiện công việc; gateway lựa chọn đường đi theo kết quả. Tác vụ quy tắc nghiệp vụ có thể liên kết quyết định DMN nếu phù hợp với thiết kế.

Pool/lane cần dựa vào ranh giới participant và trách nhiệm đã được xác nhận. Không tạo hai pool độc lập cho trưởng bộ phận và giám đốc chỉ vì họ là hai kết quả của ngưỡng. Nếu họ là các vai trò trong cùng process, có thể dùng cách tổ chức phù hợp ở mô hình chi tiết.

Khi trả bổ sung, phải chọn rõ phạm vi: kết thúc lượt và nhận lượt mới có liên kết, hoặc giữ instance chờ. Không đặt end rồi kéo sequence flow ra điểm nhận bổ sung. Khi bản gửi lại thay đổi dữ liệu, cần đi qua kiểm tra tiền trước chứng từ theo phạm vi đã chọn.

## 6. Từ cấp duyệt tới quyền của người thực hiện

Một ma trận quyền hữu ích cần mô tả thao tác trên đối tượng trong ngữ cảnh. Chỉ có một cột chức danh là chưa đủ cho mọi quyết định thực thi.

| Thao tác | Điều đã biết từ bài | Nội dung phải xác nhận trước đặc tả đầy đủ |
|---|---|---|
| Kiểm tra tiền | Phải xảy ra đầu tiên | Người/hệ thống thực hiện, mọi đường tiếp nhận |
| Kiểm tra chứng từ | Phải trước chọn cấp | Trách nhiệm, danh mục và nguồn bằng chứng |
| Duyệt phiếu dưới 20 triệu | Trưởng bộ phận khi tiền hợp lệ và đủ chứng từ | Người dùng cụ thể, phạm vi tổ chức, trạng thái có hiệu lực |
| Duyệt phiếu từ 20 triệu | Giám đốc khi tiền hợp lệ và đủ chứng từ | Người dùng cụ thể và các điều kiện quyền trong thực tế |
| Phân công lại | Chưa có quy định quyền | Ai được làm, lý do, điều kiện và cách giữ lịch sử |
| Duyệt thay/ủy quyền | Chưa được cung cấp | Có tồn tại không và quy định chính xác nếu có |
| Sửa ngưỡng/quy tắc | Chưa được cung cấp | Trách nhiệm, kiểm tra và quản lý thay đổi |

Trong thiết kế, cần phân biệt:

- **Có tài khoản:** xác định người đang tương tác.
- **Có vai trò phù hợp:** dữ liệu quyền được xác minh từ nguồn đáng tin cậy của hệ thống.
- **Được xử lý phiếu này:** phạm vi và ngữ cảnh phù hợp theo quy định đã xác nhận.
- **Được thực hiện lúc này:** trạng thái, phiên bản và điều kiện hiện tại còn cho phép.

Các điều kiện cụ thể ngoài ngưỡng phải được khảo sát. Một nhãn vai trò do giao diện gửi lên không nên tự được coi là bằng chứng quyền đã xác minh trong thiết kế thực thi; cần xác định nguồn quyền thật sự được sử dụng.

Nếu chưa ánh xạ được người phù hợp, không tự chuyển cho bất kỳ người nào hoặc cho cấp khác. Ghi trạng thái/vấn đề cần xử lý và xác nhận cơ chế phân công. Bài tập không cung cấp quyền thay thế để dùng làm mặc định.

## 7. Quyền phải được kiểm tra tại thời điểm thao tác

Ẩn nút duyệt trên giao diện có thể hỗ trợ trải nghiệm nhưng không thay thế kiểm tra quyền ở điểm thực hiện hành vi. Một yêu cầu có thể đi từ đường khác hoặc dùng dữ liệu đã cũ.

Ví dụ giả lập: lúc phân công, phiếu 19 triệu đủ chứng từ, người nhận là trưởng bộ phận. Trước khi thao tác duyệt, số tiền được thay thành 20 triệu. Kết quả chọn cấp cũ không còn đủ căn cứ cho giá trị mới.

To-Be cần xác định:

- Quyết định gắn với phiên bản dữ liệu nào?
- Khi trường ảnh hưởng điều kiện thay đổi, quyết định/phân công cũ được xử lý thế nào?
- Ai được phép sửa và ở trạng thái nào? Quy định này đã có chưa?
- Tại lúc thao tác, điều kiện và quyền có còn phù hợp không?
- Nếu không phù hợp, hệ thống từ chối thao tác hay chuyển quy trình ra sao theo quy định được xác nhận?

Điều có thể kết luận từ quy tắc là không dùng kết quả 19 triệu cũ để cho phép trưởng bộ phận xử lý giá trị 20 triệu mới như thể không có thay đổi. Cách mở lại, hủy hay phân công lại cần được đặc tả, không tự suy ra một chính sách duyệt lại hoàn chỉnh.

## 8. Thiết kế kiểm soát ngăn ngừa, phát hiện và khắc phục

| Rủi ro | Kiểm soát đề xuất | Bằng chứng cần giữ | Giới hạn cần nêu |
|---|---|---|---|
| Tiền sai vẫn đi tiếp | Xác thực số nguyên dương trước các bước sau | Giá trị, kết quả kiểm tra và phiên bản dữ liệu | Cách xử lý đầu vào không đọc được cần xác nhận |
| Chọn cấp khi thiếu chứng từ | Điều kiện bắt buộc đủ chứng từ trước D3 | Kết quả tại thời điểm chọn cấp | Không tự tạo danh mục chứng từ |
| Sai biên 20 triệu | Định nghĩa ngưỡng nhất quán, ca sát biên | Phiên bản quy tắc và kết quả áp dụng | Không có quyền duyệt thay ngầm |
| Người không phù hợp thao tác | Kiểm tra danh tính, quyền và ngữ cảnh ở điểm thực hiện | Người thao tác, nguồn quyền, đối tượng và kết quả kiểm tra | Phạm vi quyền thực tế chưa được cung cấp |
| Dữ liệu thay đổi sau phân công | Ràng buộc quyết định với phiên bản và xử lý thay đổi ảnh hưởng điều kiện | Phiên bản trước/sau, quyết định còn hiệu lực hay không | Chính sách cập nhật/duyệt lại cần xác nhận |
| Thao tác gửi lặp tạo tác động hai lần | Định danh thao tác, kiểm soát tính lặp theo thiết kế | Mã thao tác, đối tượng, kết quả đã xử lý | Không dùng số tiền đơn độc làm khóa trùng |
| Sửa sai làm mất dấu lần đầu | Giữ lịch sử quyết định/phân công | Cấp cũ/mới, thời điểm và lý do theo quy định | Phải phân biệt hiện trạng với lịch sử |
| Không nhìn thấy sai lệch | Đối soát quyết định với dữ liệu tại thời điểm áp dụng | Phát hiện, căn cứ và cách khắc phục | Log thiếu không tự đồng nghĩa tuân thủ hoặc vi phạm |

Kiểm soát ngăn ngừa chặn sai trước tác động; kiểm soát phát hiện nhận diện sai lệch đã xuất hiện; khắc phục xử lý hậu quả và khôi phục luồng có căn cứ. Không để mọi rủi ro chỉ có một dòng “người dùng kiểm tra kỹ”.

Cũng không coi thiết kế trên giấy là bằng chứng vận hành. Cần kiểm tra các đường thực thi, ca biên và dữ liệu thực tế trong phạm vi phù hợp.

### Ví dụ độc lập về thao tác gửi trùng

Đơn hàng giả lập 900.000 đồng có hai yêu cầu hoàn riêng 300.000 và 200.000 đồng; yêu cầu thứ hai được gửi lại. Giả định cả hai yêu cầu duy nhất đã hoàn thành thành công và không có giao dịch khác.

Tổng hoàn duy nhất là 500.000 đồng, còn 400.000 đồng. Kiểm soát lặp phải ngăn việc thực hiện thêm 200.000 đồng cho cùng yêu cầu, đồng thời giữ yêu cầu thứ hai hợp lệ. Không dùng mã đơn hàng đơn độc để coi mọi lần hoàn là trùng; cũng không dùng số tiền đơn độc để nhận diện cùng một yêu cầu.

Ví dụ này chỉ minh họa định danh và tác động lặp, không cung cấp chính sách quyền duyệt hoàn tiền cho quy trình phiếu.

## 9. Ghi nhận quyết định để có thể đối soát

Một thiết kế dữ liệu quyết định có thể cần các nhóm thông tin:

| Nhóm | Nội dung minh họa |
|---|---|
| Định danh | Mã phiếu, mã lượt, mã quyết định và mã lần phân công/thao tác |
| Đầu vào | Số tiền, đơn vị, kết quả chứng từ và phiên bản dữ liệu đã dùng |
| Căn cứ | Phiên bản quy tắc, điều kiện đã đánh giá, nguồn kết quả |
| Kết quả chọn cấp | Cấp yêu cầu, người được phân công khi đã ánh xạ |
| Thao tác | Người thực hiện, thời điểm, hành động, kết quả kiểm tra quyền và kết quả nghiệp vụ nếu có |
| Thay đổi | Quyết định/phân công trước đó, thay đổi liên quan và lý do theo quy định |
| Chất lượng bằng chứng | Nguồn, mốc thời gian và phần chưa xác minh |

Không nhất thiết gom mọi dữ liệu vào một bản ghi hoặc sao chép toàn bộ hồ sơ. Điều cần là liên kết được quyết định với đúng đầu vào và quy tắc tại thời điểm đó, theo thiết kế dữ liệu thực tế.

Cần phân biệt ít nhất ba mốc: hệ thống đánh giá cấp, công việc được phân công và người có quyền thực hiện quyết định duyệt. Nếu chỉ lưu bản cuối, một lần sai cấp rồi sửa có thể biến mất khỏi báo cáo chất lượng lần đầu.

Thời điểm nhận bản tin cũng không tự là thời điểm hành vi xảy ra. Nếu log tới muộn hoặc trùng, phải đối soát định danh, nguồn thời gian và thứ tự đáng tin cậy trước khi kết luận vi phạm thứ tự.

## 10. Đo chờ và sai cấp mà không nhầm với quyền duyệt thực tế

Định nghĩa dùng trong bài:

> Tỷ lệ sai cấp lần đầu = số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên sai cấp / tổng lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên trong tập quan sát.

> Chờ sau phân công = lúc người nhận lần đầu bắt đầu xử lý − lúc phân công lần đầu.

Sai cấp phân công khác với thao tác duyệt không đủ quyền. Muốn đo loại thứ hai cần người đã thao tác, ngữ cảnh quyền và kết quả kiểm tra tại lúc thao tác. Không suy ra đã có phê duyệt trái quyền chỉ từ một bản ghi phân công sai.

Phiếu thiếu chứng từ chưa được phép chọn cấp không nằm trong mẫu số sai cấp ở trên; nếu đã chọn sớm, cần ghi vi phạm thứ tự riêng. Phiếu chưa xác minh được chứng từ cũng không tự coi là đủ.

Phiếu chưa bắt đầu tại mốc chốt có tuổi chờ mở, chưa có thời gian chờ hoàn tất. Nếu phân sai rồi sửa, thời điểm người nhận sai cấp bắt đầu không thay thế mốc đúng cấp bắt đầu. Cần giữ các định nghĩa này khi đánh giá To-Be.

## 11. Bài thực hành

### Đề bài

Dùng quy tắc của bài. Dữ liệu sau là các lượt giả lập khác nhau, có bằng chứng tiền và chứng từ tại lúc phân công như mô tả. Các thời điểm cùng ngày, cùng múi giờ; mốc chốt là 10:00. Số tiền có đơn vị đồng; dấu “—” không phải 0.

| Lượt | Số tiền | Chứng từ/diễn biến | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| D01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| D02 | 20.000.000 | Đủ; sau sai cấp có chuyển lại | Trưởng bộ phận | 09:05 | 09:20 |
| D03 | 0 | Dừng trước kiểm tra chứng từ/chọn cấp | Chưa chọn | — | — |
| D04 | 25.000.000 | Thiếu; thực tế chọn cấp rồi mới trả bổ sung | Giám đốc | 09:15 | — |
| D05 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:35 |
| D06 | 18.000.000 | Đủ; còn chưa bắt đầu tại 10:00 | Trưởng bộ phận | 09:20 | — |
| D07 | 25.000.000 | Chưa xác minh được; chưa chọn cấp | Chưa chọn | — | — |

Không có thời điểm đúng cấp bắt đầu sau chuyển lại của D02. Bảng không có bằng chứng ai đã thực hiện thao tác duyệt cuối cùng.

Thực hiện:

1. Lập kết quả D1–D3 cho từng lượt theo quy tắc, phân biệt kết quả mong đợi với thực tế.
2. Chỉ ra vi phạm sai cấp và vi phạm thứ tự. Vì sao D04 không được coi là đúng chỉ vì 25 triệu tương ứng giám đốc khi đủ điều kiện?
3. Với D07, vì sao chưa được mặc định chứng từ đủ hoặc thiếu?
4. Tính tỷ lệ sai cấp lần đầu theo phần 10, chờ trung bình của các lần đủ điều kiện đã bắt đầu và tuổi chờ mở của D06.
5. Có thể kết luận tỷ lệ duyệt không đủ quyền từ bảng không? Cần bổ sung dữ liệu gì?
6. Một phiếu 19 triệu đủ chứng từ được phân cho trưởng bộ phận, sau đó số tiền đổi thành 20 triệu trước thao tác. Nêu điều cần kiểm tra và phần chính sách chưa được cung cấp.
7. Viết ít nhất ba câu hỏi về ánh xạ người dùng, ủy quyền hoặc phân công lại mà BA phải xác nhận, không tự điền đáp án.
8. Đề xuất ca kiểm chứng cho tiền 1,5 đồng, mốc 20 triệu và thao tác lặp cùng mã.

### Gợi ý tự đối chiếu

**Điều kiện và cấp.** D01 đủ điều kiện, cấp yêu cầu là trưởng bộ phận. D02 đủ điều kiện, cấp yêu cầu phải là giám đốc nhưng thực tế phân sai. D03 tiền không hợp lệ, không đi tiếp. D04 tiền hợp lệ nhưng thiếu chứng từ nên phải trả trước chọn cấp; thực tế đã chọn sớm. D05 đủ điều kiện tới giám đốc. D06 đủ điều kiện tới trưởng bộ phận. D07 chưa biết điều kiện chứng từ nên chưa đủ căn cứ chọn cấp.

**Hai loại vi phạm.** D02 là sai cấp trong miền đủ điều kiện. D04 là chọn cấp khi điều kiện chứng từ chưa đạt, không được coi là đúng chỉ vì nhìn riêng số tiền. Cần ghi hai loại phát hiện riêng, không che D04 bằng việc loại nó khỏi mẫu số sai cấp.

**Chỉ số.** Mẫu số sai cấp gồm D01, D02, D05, D06: bốn lượt hợp lệ, đủ chứng từ có phân công đầu tiên. D02 sai, tỷ lệ 1/4 = 25%. D03, D04, D07 không thuộc mẫu số đã chọn. Chờ đã hoàn tất trong nhóm này: D01 10 phút, D02 15 phút ở người nhận lần đầu, D05 25 phút; trung bình (10+15+25)/3 = 50/3, xấp xỉ 16,67 phút. D06 có tuổi chờ mở 40 phút từ 09:20 tới 10:00, báo riêng. Không đưa 0 hoặc 40 vào trung bình hoàn tất.

**Giới hạn quyền.** Chưa có ai đã duyệt, nguồn quyền, ngữ cảnh và kết quả kiểm tra tại lúc thao tác nên không tính được tỷ lệ duyệt không đủ quyền. Phân công sai không tự chứng minh đã có quyết định duyệt sai quyền. Cũng chưa tính được chờ tới khi đúng cấp bắt đầu của D02 vì thiếu mốc đó.

**Dữ liệu thay đổi.** Cần kiểm tra phiên bản tiền/chứng từ và hiệu lực quyết định cũ. Giá trị mới 20 triệu thuộc giám đốc khi đủ điều kiện; không dùng kết quả 19 triệu để cho trưởng bộ phận tiếp tục như cũ. Cách phân công lại, ai được sửa, trạng thái nào cho phép và có cần duyệt lại sau thay đổi khác phải được xác nhận, chưa có chính sách hoàn chỉnh trong đề bài.

**Câu hỏi cần xác nhận.** Có thể hỏi nguồn ánh xạ người dùng tới vai trò là gì; phạm vi đơn vị áp dụng thế nào; có ủy quyền không và điều kiện chính xác ra sao; ai được phân công lại; lịch sử nào phải giữ. Không tự mặc định cấp cao hơn thay thế được mọi cấp thấp hơn hoặc người vắng được thay bằng bất kỳ tài khoản nào.

**Ca kiểm chứng.** Số 1,5 dương nhưng không nguyên phải bị chặn trước chọn cấp. Đúng 20 triệu, đủ chứng từ phải chọn giám đốc. Cùng mã thao tác được gửi lại phải có hành vi theo thiết kế kiểm soát lặp và không tạo tác động nghiệp vụ ngoài ý muốn; cần xác nhận khóa, kết quả trả lại và cách đối soát, không dùng số tiền làm khóa duy nhất.

## 12. Chuẩn bị đặc tả và nghiệm thu

Trước khi dùng thiết kế làm căn cứ phát triển, BA nên kiểm tra:

- Mỗi quyết định có đầu vào, miền áp dụng, kết quả và nguồn quy tắc rõ.
- Số tiền được kiểm tra trước, thiếu chứng từ trả trước chọn cấp và mốc 20 triệu thuộc giám đốc.
- Chọn cấp, ánh xạ người, kiểm tra quyền thao tác và chấp thuận cuối không bị gộp thành một kết quả mơ hồ.
- Quyền được xác minh ở điểm thực hiện, không chỉ bằng việc hiển thị nút.
- Quyết định có liên kết với phiên bản dữ liệu và quy tắc, lịch sử sửa được giữ theo yêu cầu.
- Chưa xác minh, lỗi nguồn và thiếu chứng từ được phân biệt.
- Ngoại lệ, duyệt thay, cập nhật dữ liệu và thao tác lặp có câu hỏi/yêu cầu cụ thể thay vì mặc định ngầm.
- Ca biên, sai thứ tự, người không phù hợp và dữ liệu thay đổi có cách kiểm chứng.
- Chỉ số chờ/sai cấp có đúng mẫu số, mốc chốt và cách xử lý trường hợp đang mở.

Một thiết kế điểm quyết định tốt nối được quy tắc với người có quyền, dữ liệu được sử dụng và bằng chứng của từng hành vi. Nhờ đó, To-Be không chỉ cho thấy đường đi mong muốn mà còn làm rõ điều kiện để đường đi ấy được phép xảy ra và cách kiểm tra sau thay đổi.