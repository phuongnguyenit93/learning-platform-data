# Xử lý gián đoạn do cuộc gọi, thông báo và chuyển ứng dụng

## 1. Gián đoạn là một phần bình thường của trải nghiệm di động

Người dùng không luôn ở trong ứng dụng từ đầu đến cuối một tác vụ. Họ có thể đang nhập biểu mẫu thì nhận cuộc gọi, kéo bảng thông báo xuống để đọc mã xác thực, chuyển sang ứng dụng bản đồ, khóa màn hình hoặc mở một thông báo dẫn đến tác vụ khác. Khi quay lại, họ thường muốn **tiếp tục công việc đang làm**, không phải bắt đầu lại.

Trong thiết kế trải nghiệm (*User Experience — UX*) cho **Android và iOS**, xử lý gián đoạn là thiết kế đầy đủ đường đi **trước khi rời ứng dụng → trong lúc bị gián đoạn → khi quay lại → khi cần khôi phục**. Đó là sự phối hợp của giao diện, vòng đời ứng dụng, lưu trữ ngoại tuyến, quyền truy cập, trạng thái máy chủ và giới hạn tác vụ nền. Dùng SDK gốc hay công nghệ đa nền tảng không làm mất đi trách nhiệm bảo vệ công việc của người dùng.

**Ví dụ xuyên suốt (giả định):** một kỹ thuật viên đang tạo biên bản kiểm tra thiết bị trên điện thoại. Người này đã nhập nhận xét, chọn ba ảnh, nhưng chưa gửi. Đúng lúc đó có cuộc gọi; sau cuộc gọi, họ mở bản đồ để đi đến địa điểm tiếp theo rồi quay lại. Một trải nghiệm đạt yêu cầu phải giúp họ biết biên bản đã được lưu chưa, các ảnh còn đầy đủ không và việc gửi có thực sự hoàn tất trên máy chủ hay không.

Sau bài này, người học có thể:

1. Phân loại gián đoạn theo nguồn gây ra, thời gian, khả năng quay lại và mức rủi ro.
2. Thiết kế trạng thái **đang làm**, **đã lưu cục bộ**, **đang gửi**, **đã gửi thành công** và **cần khôi phục** rõ ràng.
3. Xây dựng luồng UX cho cuộc gọi, thông báo, chuyển ứng dụng và tình huống hệ điều hành kết thúc tiến trình.
4. Liên hệ yêu cầu UX với vòng đời Android/iOS, lưu trữ bền vững và tác vụ nền.
5. Thiết kế bài kiểm thử, chỉ số và tiêu chí nghiệm thu cho khả năng tiếp tục tác vụ.

## 2. Phân biệt sự kiện gián đoạn và hậu quả đối với ứng dụng

| Tình huống | Người dùng đang trải qua điều gì? | Ứng dụng có thể gặp điều gì? | Câu hỏi UX cần giải quyết |
|---|---|---|---|
| Có cuộc gọi đến | Chấp nhận, từ chối hoặc bỏ qua cuộc gọi; có thể nói chuyện lâu | Mất focus, bị che một phần hoặc chuyển vào nền tùy OS và giao diện cuộc gọi | Nội dung nhập dở còn không? Khi quay lại, có tiếp tục đúng bước không? |
| Kéo bảng thông báo / mở Trung tâm điều khiển | Kiểm tra thông tin nhanh rồi đóng lại | Thay đổi focus, che màn hình, không nhất thiết kết thúc hoạt động hiện tại | Có cần tạm dừng nội dung nhạy cảm, video, thao tác theo thời gian không? |
| Nhấn một thông báo | Chuyển đến tác vụ khác, có thể là màn hình khác của cùng ứng dụng | Nhận deep link hoặc điều hướng đến nội dung mới; ứng dụng có thể đã chạy hoặc chưa | Tác vụ cũ được giữ ở đâu và làm sao quay về? |
| Mở camera, trình duyệt, bản đồ hoặc ứng dụng xác thực | Tạm rời ứng dụng để hoàn thành việc liên quan | Ứng dụng vào nền; quyền truy cập, kết quả trả về hoặc phiên có thể thay đổi | Khi trở lại có ghép đúng kết quả vào tác vụ gốc không? |
| Bấm Home / chuyển qua màn hình đa nhiệm | Tạm làm việc khác hoặc quay lại sau nhiều giờ | Ứng dụng vào nền; hệ điều hành có thể giữ hoặc kết thúc tiến trình | Có khôi phục tác vụ sau khi tiến trình bị kết thúc không? |
| Khóa màn hình, thay đổi cấu hình hoặc hệ thống thu hồi tài nguyên | Không chủ động hủy tác vụ | Giao diện có thể được tạo lại; tiến trình có thể bị loại bỏ | Dữ liệu bền vững và trạng thái giao diện được phục hồi ở mức nào? |
| Mất mạng trong khi người dùng tạm rời ứng dụng | Không thấy tiến trình gửi đã dừng hoặc chưa | Yêu cầu API timeout, retry, hoặc phản hồi máy chủ đến muộn | Có gửi trùng, báo thành công sai hoặc làm mất bản nháp không? |

**Phân biệt quan trọng:** bị che giao diện, mất focus, chuyển sang nền, hủy màn hình và bị hệ điều hành kết thúc tiến trình là **các trạng thái khác nhau**. Cuộc gọi đến không có nghĩa ứng dụng chắc chắn bị đóng; bấm Home cũng không có nghĩa tiến trình bị hủy ngay. UX cần đúng trong nhiều diễn biến có thể xảy ra, thay vì phụ thuộc vào một chuỗi callback giả định.

Hãy phân loại tác vụ theo hậu quả gián đoạn:

- **Dễ tiếp tục:** xem danh sách, đọc tài liệu, tìm kiếm; nên nhớ vị trí và bộ lọc nếu có ích.
- **Có dữ liệu chưa gửi:** điền biểu mẫu, chỉnh sửa ảnh, tạo đơn; phải bảo vệ nội dung và tránh thao tác trùng.
- **Có thời hạn hoặc tài nguyên tạm:** giữ chỗ, quét mã OTP, phiên đăng nhập, xác thực thanh toán; cần kiểm tra lại hiệu lực khi quay về.
- **Đang dùng thiết bị/tài nguyên:** quay video, thu âm, định vị, camera; cần thiết kế rõ tạm dừng, kết thúc và phục hồi theo quyền, chính sách hệ điều hành.
- **Nhạy cảm hoặc có rủi ro cao:** dữ liệu sức khỏe, thông tin tài chính, tài khoản; cần xác thực lại, che nội dung khi thích hợp mà không xóa nhầm công việc.

## 3. Năm nguyên tắc UX khi người dùng quay lại

### 3.1. Bảo toàn nỗ lực đã bỏ ra

Ưu tiên giữ **dữ liệu người dùng đã tạo**, như văn bản, lựa chọn, ảnh đính kèm, bản nháp và vị trí đang làm. Với tác vụ dài, lưu tiến độ theo từng bước hoặc tự động lưu tại các thời điểm phù hợp. Không dựa vào việc người dùng luôn kịp bấm “Lưu” trước cuộc gọi.

Tuy nhiên, một ứng dụng không thể bảo đảm mọi ký tự cuối cùng đều được ghi xuống đĩa nếu tiến trình bị chấm dứt đột ngột trước khi lưu. Vì vậy, cần thiết kế **chính sách lưu rõ ràng**, ghi bền vững đủ sớm, thử nghiệm cửa sổ mất dữ liệu và chỉ hiện thông báo “Đã lưu” sau khi thao tác lưu tương ứng thành công.

### 3.2. Khôi phục đúng ngữ cảnh, không chỉ đúng màn hình

Quay lại đúng màn hình nhưng xóa hết biểu mẫu vẫn là thất bại. Ngữ cảnh có thể gồm **mã công việc, bước hiện tại, trường đang chỉnh sửa, bộ lọc, vị trí cuộn, các ảnh đã chọn và trạng thái gửi**. Không phải thông tin nào cũng cần lưu lâu; cần phân biệt trạng thái tạm với dữ liệu nghiệp vụ.

### 3.3. Trạng thái phải đúng sự thật và có thể hành động

“Đã lưu trên thiết bị” khác “Đã gửi lên máy chủ”. Nếu kết nối gián đoạn khi gửi, ứng dụng không được suy đoán thất bại hay thành công chỉ từ việc timeout. Cần có trạng thái chờ xác minh/đồng bộ, cách thử lại an toàn và thông tin giúp người dùng biết bước tiếp theo.

### 3.4. Tôn trọng ý định và sự chú ý của người dùng

Không tự mở lại bàn phím, bật âm thanh lớn hoặc đưa người dùng sang một màn hình khác nếu việc đó gây bất ngờ. Nếu người dùng chủ động mở một thông báo về việc mới, ứng dụng có thể đưa họ đến việc mới **sau khi bảo toàn việc cũ**; tránh tự động chuyển trang giữa khi họ đang nhập dữ liệu.

### 3.5. Không đánh đổi an toàn và quyền riêng tư để giữ trạng thái

Giữ bản nháp có thể cần mã hóa và kiểm soát quyền truy cập; khi phiên đăng nhập hết hạn hoặc tài khoản đổi, phải xác minh lại trước khi hiển thị dữ liệu nhạy cảm. Trải nghiệm tốt không đồng nghĩa bỏ qua xác thực vì người dùng vừa quay lại ứng dụng.

## 4. Thiết kế bản đồ trạng thái cho một tác vụ có thể bị gián đoạn

Trong ví dụ biên bản hiện trường, cần tách **trạng thái dữ liệu** khỏi **trạng thái hiển thị** và **trạng thái đồng bộ**. Sau đây là tập trạng thái minh họa:

| Trạng thái | Ý nghĩa | Gợi ý hiển thị | Điều kiện chuyển tiếp |
|---|---|---|---|
| Đang chỉnh sửa | Có thay đổi chưa ghi bền vững | “Chưa lưu thay đổi” hoặc chỉ báo đang nhập phù hợp | Bắt đầu lưu, hủy có xác nhận |
| Đang lưu cục bộ | Hệ thống đang ghi vào nơi lưu trữ bền vững | “Đang lưu…” | Lưu thành công hoặc lỗi lưu |
| Đã lưu cục bộ | Dữ liệu đã được lưu trên thiết bị | “Đã lưu trên thiết bị” | Tiếp tục sửa hoặc đưa vào hàng đợi gửi |
| Chờ đồng bộ | Chưa nhận xác nhận từ máy chủ | “Chờ đồng bộ” | Gửi khi điều kiện phù hợp |
| Đang đồng bộ | Yêu cầu được gửi hoặc đang xác minh kết quả | “Đang đồng bộ…” | Máy chủ xác nhận, lỗi hoặc chưa rõ kết quả |
| Đồng bộ lỗi / chưa xác minh | Chưa thể xác nhận kết quả, bản cục bộ vẫn còn | “Chưa đồng bộ · Thử lại” hoặc “Đang xác minh” tùy thực tế | Thử lại với định danh ổn định, kiểm tra trạng thái máy chủ |
| Đã đồng bộ | Máy chủ xác nhận lưu thành công | “Đã đồng bộ” và biên nhận nếu có | Xem biên bản hoặc thực hiện bước nghiệp vụ tiếp theo |
| Cần xác thực lại | Phiên không còn hiệu lực hoặc quyền đã thay đổi | “Đăng nhập để tiếp tục” | Xác thực xong và kiểm tra quyền với dữ liệu gốc |

Nên có **định danh bản nháp ổn định** để lưu và khôi phục đúng biên bản. Nếu gửi dữ liệu lên máy chủ, dùng một **định danh yêu cầu ổn định/idempotency key** theo quy tắc backend để retry không tạo thêm biên bản. Idempotency ở máy chủ là yêu cầu kỹ thuật quan trọng: chỉ chặn nút “Gửi” trên giao diện là chưa đủ khi ứng dụng bị gián đoạn hoặc phản hồi mạng bị mất.

### 4.1. Chọn thông tin phải lưu và thời hạn lưu

| Dữ liệu | Mức cần bảo vệ | Cách tiếp cận thích hợp |
|---|---|---|
| Nội dung biểu mẫu, lựa chọn, ghi chú | Bắt buộc với tác vụ đang làm | Lưu nháp bền vững theo sự kiện/định kỳ hợp lý; khôi phục sau khi mở lại tiến trình |
| Ảnh, tệp đính kèm | Bắt buộc nếu người dùng đã xác nhận chọn | Bảo đảm đường dẫn hoặc bản sao tệp còn truy cập được; kiểm tra quyền truy cập tệp sau khi khôi phục |
| Định danh công việc/bản nháp và trạng thái gửi | Bắt buộc | Lưu cùng dữ liệu tác vụ và đồng bộ với trạng thái thực tế ở máy chủ |
| Bước biểu mẫu hiện tại | Nên giữ | Khôi phục nếu vẫn hợp lệ; nếu dữ liệu/phiên thay đổi, dẫn đến bước hợp lý |
| Vị trí cuộn, tab, focus, bàn phím | Tùy tác vụ | Giữ bằng trạng thái UI hoặc lưu nhẹ; tránh mở bàn phím đột ngột |
| Token phiên, bí mật, dữ liệu cá nhân | Nhạy cảm | Sử dụng cơ chế bảo mật nền tảng và chính sách lưu/đăng xuất; không ghi vào log hoặc snapshot thiếu bảo vệ |
| Dữ liệu đã hết hạn, quyền không còn | Không tự khôi phục vô điều kiện | Xác minh thời hạn/quyền khi người dùng quay lại |

**Không lưu mọi thứ vào một đối tượng trạng thái giao diện.** Trạng thái cuộn vài pixel và biên bản có ảnh có nhu cầu lưu rất khác nhau. Dữ liệu quan trọng cần được ghi bền vững; trạng thái hiển thị có thể được tái tạo từ dữ liệu đó.

### 4.2. Mẫu bản ghi khôi phục

Mẫu sau minh họa cấu trúc dữ liệu logic để nhóm UX, ứng dụng và backend trao đổi; tên trường do dự án tự thống nhất:

~~~json
{
  "draftId": "draft-local-42",
  "workOrderId": "WO-204",
  "currentStep": "add-photos",
  "formData": {
    "result": "Cần bảo trì",
    "note": "Có rung bất thường"
  },
  "attachments": [
    {"localId": "photo-1", "state": "stored-locally"}
  ],
  "localSaveState": "saved",
  "syncState": "pending",
  "requestId": "submit-WO-204-draft-42",
  "lastSavedAt": "2026-12-15T08:30:00+07:00"
}
~~~

Các mã, thời điểm và dữ liệu trên đều là **ví dụ giả định**, không phải dữ liệu dự án. Trong hệ thống thật, nội dung nhạy cảm không nên được đưa vào sự kiện phân tích hoặc nhật ký; tệp đính kèm phải có cơ chế bảo vệ và vòng đời riêng.

## 5. Luồng UX khi có cuộc gọi đến

Cuộc gọi có thể đến vào lúc người dùng **đang nhập**, **đang gửi**, **đang chụp ảnh** hoặc **đang xem dữ liệu nhạy cảm**. Không nên coi tất cả trường hợp như nhau.

### Trước khi rời màn hình

1. Ghi nhận thay đổi quan trọng theo chính sách lưu nháp, tốt nhất trước khi xác nhận một bước đã hoàn thành.
2. Nếu có thao tác dài như tải ảnh hoặc gửi báo cáo, tách kết quả nghiệp vụ khỏi trạng thái màn hình: không gửi thêm một yêu cầu mới chỉ vì giao diện được tạo lại.
3. Với thu âm, ghi hình hoặc thao tác cần tài nguyên camera/microphone, tuân thủ quyền và giới hạn tài nguyên của OS; hiển thị kết quả phù hợp khi hoạt động bị tạm dừng hoặc dừng hẳn.
4. Tránh hiển thị thông báo toàn màn hình đột ngột khi người dùng đang xử lý cuộc gọi.

### Khi quay lại

- **Còn đúng ngữ cảnh:** mở lại công việc hoặc màn hình mà người dùng đang dùng; nếu cần xác thực lại, chuyển đến xác thực rồi trả về đúng tác vụ sau khi kiểm tra quyền.
- **Có dữ liệu đã lưu:** hiển thị biểu mẫu đã điền và ảnh còn khả dụng; nếu có thay đổi chưa được lưu, phải biểu đạt trung thực thay vì thông báo đã lưu toàn bộ.
- **Có thao tác đang diễn ra:** cập nhật trạng thái bằng kết quả hiện tại (ví dụ máy chủ đã nhận), không lặp lại yêu cầu chỉ để dựng lại màn hình.
- **Có lỗi phát sinh:** cho phép sửa, thử lại hoặc giữ nháp; thông điệp nói rõ điều gì còn an toàn.

**Tránh mẫu thiết kế:** khi quay lại sau cuộc gọi, ứng dụng tự trở về trang chủ và xóa biểu mẫu. Ngay cả khi người dùng có thể tìm lại công việc, việc buộc họ nhập lại tạo ra rủi ro mất dữ liệu và cảm giác không đáng tin cậy.

## 6. Luồng UX khi người dùng xem hoặc mở thông báo

Cần tách ba trường hợp: **thông báo che tạm màn hình**, **người dùng mở một thông báo dẫn đến nội dung khác**, và **ứng dụng cần gửi thông báo khi đang ở nền**.

### 6.1. Thông báo chỉ xuất hiện hoặc người dùng kéo khu vực thông báo

Giữ trạng thái tác vụ hiện tại. Không tự đặt lại form, không hủy yêu cầu và không giả định người dùng đã rời ứng dụng hoàn toàn. Khi khôi phục focus, ưu tiên giữ vị trí và nội dung đã nhập. Với thao tác phát nội dung, thu âm hoặc dữ liệu nhạy cảm, cần quy định xử lý riêng theo hành vi hệ điều hành và lựa chọn người dùng.

### 6.2. Người dùng nhấn thông báo dẫn vào cùng ứng dụng

Ví dụ: khi đang tạo biên bản A, người dùng nhấn thông báo “Biên bản B cần bổ sung ảnh”. Luồng nên:

1. Giữ tiến độ A trước khi điều hướng; nếu không lưu được, giải thích và đưa lựa chọn an toàn.
2. Xác minh thông báo còn hợp lệ, tài khoản hiện tại có quyền xem B và B có tồn tại không.
3. Điều hướng đến **đúng tài nguyên B**, tránh tạo nhiều màn hình trùng hoặc nhiều phiên tác vụ bằng cách mở lại nhiều lần.
4. Khi người dùng hoàn tất hoặc quay lại, có lối tìm lại nháp A rõ ràng qua lịch sử, danh sách nháp hoặc ngăn xếp điều hướng phù hợp.

Đường dẫn sâu (*deep link*) không được coi là bằng chứng ủy quyền. Ứng dụng cần kiểm tra xác thực/quyền truy cập với máy chủ hoặc dữ liệu tin cậy trước khi hiển thị nội dung nhạy cảm.

### 6.3. Ứng dụng gửi thông báo khi đang ở nền

Thông báo giúp người dùng quay về khi có việc thật sự cần hành động, ví dụ báo cáo đồng bộ thất bại hoặc yêu cầu được phê duyệt. Cần cân nhắc:

- **Giá trị:** thông báo này có giúp người dùng quyết định hoặc làm tiếp việc gì không?
- **Thời điểm và tần suất:** tránh spam, gộp sự kiện lặp, tôn trọng lựa chọn tắt thông báo.
- **Quyền:** Android 13 trở lên có quyền thông báo runtime cho nhiều loại thông báo; iOS yêu cầu ủy quyền thông báo theo cơ chế nền tảng. Thiết kế đường đi nếu người dùng không cấp quyền.
- **Riêng tư:** không đưa thông tin nhạy cảm vào nội dung hiển thị trên màn hình khóa khi không cần thiết; xem xét tùy chọn ẩn bản xem trước.
- **Điểm đến:** nhấn thông báo phải mở đúng nội dung hoặc báo rằng nội dung đã hết hiệu lực, thay vì luôn mở trang chủ.

Không dựa vào push notification như phương tiện duy nhất để hoàn tất nghiệp vụ. Thông báo có thể bị tắt, bị trì hoãn, bị gộp hoặc không đến; trạng thái thật phải luôn xem được khi mở ứng dụng.

## 7. Luồng UX khi chuyển sang ứng dụng khác rồi quay lại

Người dùng có thể mở bản đồ để xem đường đi, trình duyệt để đọc tài liệu, ứng dụng xác thực để lấy mã hoặc camera để chụp ảnh. Việc chuyển ứng dụng có thể chủ động và hợp lý, nên thiết kế **đường quay lại dễ dự đoán**.

**Kịch bản xác thực:** người dùng mở ứng dụng xác thực để lấy mã, rồi quay lại màn hình nhập mã. Ứng dụng nên giữ ngữ cảnh đăng nhập nếu còn hợp lệ; đồng thời đánh giá thời gian hết hạn mã, không tự coi mã cũ là hợp lệ. Khi timeout, thông báo nguyên nhân và cung cấp cách lấy mã mới, tránh xóa thông tin người dùng không liên quan.

**Kịch bản đính kèm ảnh:** người dùng chuyển sang camera hoặc bộ chọn tệp. Khi quay về, ứng dụng cần liên kết đúng ảnh với đúng bản nháp, xử lý việc người dùng hủy chọn, quyền truy cập tệp thay đổi và trường hợp ứng dụng bị hệ điều hành kết thúc trong khi công cụ bên ngoài đang mở. Nếu lưu đường dẫn tạm, phải đảm bảo đường dẫn vẫn còn hợp lệ; nhiều URI/tệp được OS cấp quyền truy cập có vòng đời và cơ chế cấp quyền riêng.

**Kịch bản chuyển ứng dụng lâu:** nếu người dùng quay lại sau vài giờ hoặc vài ngày, có thể phải làm mới dữ liệu hoặc xác thực lại. Nên giữ nội dung nháp đã được lưu an toàn, đồng thời kiểm tra:

- Tài khoản có còn được phép mở công việc hay không.
- Công việc có bị đồng nghiệp cập nhật, hoàn thành hoặc xóa hay không.
- Phiên, giá, thời hạn giữ chỗ, mã OTP hoặc dữ liệu thời gian thực có còn hiệu lực hay không.
- Bản nháp có còn tương thích với biểu mẫu phiên bản mới hay cần di chuyển dữ liệu/giải thích không.

Nếu phát hiện xung đột, tránh âm thầm ghi đè. Hãy nêu lựa chọn hoặc quy tắc hợp nhất đã được nghiệp vụ chấp thuận.

## 8. Sơ đồ luồng khôi phục sau gián đoạn

Sơ đồ sau mô tả nguyên tắc chung, không giả định callback nào luôn chạy khi tiến trình bị hủy.

~~~mermaid
flowchart TD
    A["Người dùng đang thực hiện tác vụ"] --> B["Lưu tiến độ theo chính sách đã định"]
    B --> C{"Có gián đoạn?"}
    C -- "Không" --> D["Tiếp tục tác vụ"]
    D --> B
    C -- "Có" --> E["Cuộc gọi, thông báo hoặc chuyển ứng dụng"]
    E --> F["Người dùng mở hoặc quay lại ứng dụng"]
    F --> G{"Còn phiên và quyền hợp lệ?"}
    G -- "Không" --> H["Xác thực lại và kiểm tra quyền"]
    H --> I{"Được phép tiếp tục?"}
    I -- "Không" --> J["Hiển thị lý do và đường xử lý an toàn"]
    I -- "Có" --> K["Nạp dữ liệu bền vững và trạng thái hiện tại"]
    G -- "Có" --> K
    K --> L{"Đang xử lý yêu cầu gửi?"}
    L -- "Có" --> M["Đối chiếu trạng thái máy chủ bằng định danh ổn định"]
    L -- "Không" --> N["Khôi phục bước và nội dung đã lưu"]
    M --> O{"Máy chủ đã xác nhận?"}
    O -- "Có" --> P["Hiển thị đã hoàn tất"]
    O -- "Chưa hoặc chưa rõ" --> Q["Giữ nháp, chờ hoặc thử lại an toàn"]
    Q --> N
    N --> R["Thông báo trạng thái thật và hành động kế tiếp"]
    R --> D
~~~

Trong thực tế, bước lưu trước gián đoạn **không luôn được kích hoạt kịp** khi hệ điều hành đóng tiến trình. Vì vậy, bảo đảm dữ liệu nằm ở **các lần lưu trước đó** và cơ chế khôi phục đọc lại nguồn dữ liệu bền vững. Nếu quy trình cho phép mất một vài ký tự kể từ lần tự lưu gần nhất, phải xác định rõ và kiểm thử khoảng mất dữ liệu đó; với dữ liệu quan trọng nên giảm khoảng này tối đa.

## 9. Chuyển yêu cầu UX thành thiết kế kỹ thuật Android và iOS

UX cần mô tả kết quả và nhánh xử lý; kỹ sư hiện thực theo SDK và kiến trúc đã chọn. Bảng sau là **gợi ý ánh xạ trách nhiệm**, không phải một mẫu code bắt buộc.

| Yêu cầu UX | Android | iOS | Lưu ý chung |
|---|---|---|---|
| Nhớ màn hình/bước đang mở | Activity/Fragment hoặc Navigation; ViewModel, SavedStateHandle cho trạng thái nhỏ phù hợp | SwiftUI state/SceneStorage hoặc state restoration của UIKit tùy kiến trúc | Trạng thái UI tạm không thay thế cơ sở dữ liệu nháp. |
| Lưu biểu mẫu sau tiến trình bị kết thúc | Lưu bền vững bằng Room/SQLite hoặc cơ chế thích hợp | SwiftData/Core Data/SQLite hoặc cơ chế thích hợp | Xác nhận ghi thành công; có chiến lược di chuyển schema. |
| Phát hiện thay đổi foreground/background | Vòng đời Activity/ProcessLifecycleOwner khi phù hợp | scenePhase trong SwiftUI hoặc vòng đời UIScene/UIApplication | Callback giúp phản ứng với thay đổi; không phải bảo đảm sẽ được gọi trước khi bị kill. |
| Lấy kết quả từ camera/bộ chọn tệp | Activity Result APIs, quản lý URI và quyền liên quan | Photo picker, document picker hoặc API tương ứng, quản lý quyền truy cập tệp | Ảnh phải gắn với đúng draft và còn đọc được sau phục hồi. |
| Đồng bộ sau khi mất mạng | WorkManager với ràng buộc và chính sách retry hợp lý | BackgroundTasks hoặc cơ chế nền phù hợp với loại tác vụ | Hệ điều hành có thể trì hoãn hoặc không chạy công việc ngay; không cam kết thời gian nền tuyệt đối. |
| Xử lý thông báo và deep link | Notification intent, navigation/deep link, kiểm tra quyền | UNUserNotificationCenter, scene/navigation và universal link/deep link khi dùng | Luôn kiểm tra trạng thái, quyền và tính hợp lệ trước khi điều hướng. |
| Bảo vệ dữ liệu khi đa nhiệm | Quản lý nội dung nhạy cảm khi app ra nền, chính sách ảnh xem trước | Quản lý nội dung nhạy cảm khi chuyển scene/nền, ảnh xem trước | Dùng kỹ thuật nền tảng tương ứng; cân bằng riêng tư và khả năng quay lại. |

### 9.1. Tại sao không chỉ lưu trong callback vòng đời?

Trên Android, hệ thống có thể hủy tiến trình trong khi ứng dụng ở nền; các callback như khi Activity dừng/hủy **không phải cơ chế lưu dữ liệu bảo đảm** cho mọi tình huống. Trên iOS, chuyển scene vào nền cũng không đồng nghĩa ứng dụng sẽ có đủ thời gian hoàn tất mọi thao tác lưu; hệ thống có thể kết thúc ứng dụng mà không gọi callback kết thúc mong đợi.

Kiến trúc đáng tin cậy hơn là cập nhật bản nháp theo các sự kiện nghiệp vụ và lưu bền vững trong khi người dùng đang thao tác, ví dụ sau khi kết thúc trường nhập hoặc theo chính sách tự lưu với debounce. Có thể dùng callback vòng đời như **cơ hội bổ sung** để lưu/trả tài nguyên, nhưng không đặt toàn bộ tính đúng đắn của dữ liệu vào callback cuối cùng.

### 9.2. Phân biệt UI state, dữ liệu bền vững và kết quả máy chủ

- **UI state:** tab đang chọn, focus, vị trí cuộn, trạng thái dialog; có thể được giữ/tái dựng bằng công cụ quản lý trạng thái nền tảng.
- **Dữ liệu bền vững:** bản nháp, ảnh, khóa yêu cầu, tiến độ nghiệp vụ; phải khôi phục sau khởi động lại tiến trình theo cam kết sản phẩm.
- **Trạng thái máy chủ:** biên bản đã nhận, thanh toán được ghi nhận, lịch đặt được xác nhận; cần truy vấn hoặc đồng bộ đúng nguồn sự thật khi quay lại.

Chỉ dựng lại UI state không chứng minh dữ liệu đã được lưu; chỉ có bản nháp trên thiết bị không chứng minh máy chủ đã nhận.

### 9.3. Khi chọn giải pháp đa nền tảng

Flutter, React Native hoặc các giải pháp khác có thể chia sẻ phần lớn giao diện và logic, nhưng vẫn cần thực hiện và kiểm thử riêng các tình huống: app vào nền/ra nền, process death, chuyển scene, quyền camera/thông báo, deep link, lưu ảnh, tác vụ nền và thao tác Back. Gói thư viện trừu tượng hóa vòng đời không loại bỏ các giới hạn của Android và iOS. Chọn giải pháp dựa trên năng lực đáp ứng mục tiêu UX, yêu cầu tích hợp SDK gốc và chi phí vận hành/kiểm thử trên hai nền tảng.

## 10. Viết thông điệp giúp người dùng hiểu trạng thái sau gián đoạn

Thông điệp nên **ngắn, đúng thực tế, có bước tiếp theo**; không dùng màu sắc là tín hiệu duy nhất. Các câu dưới đây là gợi ý cần tùy biến theo sản phẩm:

| Tình huống | Thông điệp nên hiển thị | Tránh dùng |
|---|---|---|
| Bản nháp vừa được ghi thành công | “Đã lưu trên thiết bị lúc 09:42” | “Hoàn tất” nếu chưa gửi lên máy chủ |
| Chưa có mạng | “Đã lưu trên thiết bị · Chờ có mạng để đồng bộ” | “Gửi thành công” |
| Gửi đang tiến hành | “Đang đồng bộ biên bản…” | “Đã đồng bộ” trước xác nhận |
| Không rõ máy chủ đã nhận chưa | “Đang kiểm tra trạng thái gửi. Dữ liệu vẫn được lưu trên thiết bị.” | “Gửi thất bại, hãy tạo biên bản mới” |
| Cần đăng nhập lại | “Phiên đăng nhập đã hết hạn. Đăng nhập để tiếp tục biên bản đã lưu.” | “Có lỗi. Vui lòng thử lại” |
| Không thể lưu do đầy bộ nhớ | “Chưa lưu được thay đổi. Hãy giải phóng dung lượng rồi thử lại.” | “Đã lưu” |
| Một công việc không còn quyền truy cập | “Bạn không còn quyền mở công việc này. Liên hệ quản lý nếu cần hỗ trợ.” | Tự hiển thị dữ liệu nhạy cảm cũ |

Thông điệp “Dữ liệu vẫn được lưu trên thiết bị” **chỉ được dùng nếu ứng dụng đã xác minh việc lưu thành công**. Nếu chưa lưu, cần phản ánh đúng trạng thái và cung cấp phương án an toàn.

Với ứng dụng hỗ trợ **TalkBack** và **VoiceOver**, cập nhật trạng thái quan trọng nên được trình đọc màn hình tiếp cận, nhưng tránh phát quá nhiều thông báo khi người dùng trở lại sau cuộc gọi. Giữ thứ tự focus hợp lý; khi có lỗi nhập, dẫn người dùng đến vị trí cần sửa. Khi chữ được phóng to, thông báo trạng thái và nút khôi phục vẫn phải đọc và bấm được.

## 11. Tiêu chí nghiệm thu và ma trận kiểm thử gián đoạn

Một tiêu chí tốt phải nêu **điều kiện bắt đầu, sự kiện gián đoạn, kết quả khi quay lại và bằng chứng**. Những kịch bản dưới đây áp dụng cho sản phẩm giả định; nhóm phát triển phải điều chỉnh theo dữ liệu, quyền và thiết bị được hỗ trợ.

| Tình huống kiểm thử | Chuỗi thao tác | Kết quả chấp nhận |
|---|---|---|
| Cuộc gọi giữa lúc nhập | Nhập nhiều trường → nhận cuộc gọi → quay lại | Khôi phục được dữ liệu đã lưu, bước và ngữ cảnh phù hợp; không xuất hiện biên bản mới ngoài ý muốn. |
| Xem bảng thông báo rồi quay lại | Gõ ghi chú → kéo bảng thông báo → đóng | Không đặt lại biểu mẫu, không nhảy về trang chủ. |
| Nhấn thông báo về công việc khác | Sửa A → nhấn thông báo B → quay về A | A còn bản nháp; B mở đúng tài nguyên có quyền truy cập; điều hướng không trùng màn hình. |
| Chuyển sang camera hoặc picker | Đang thêm ảnh → mở bộ chọn → chọn/hủy → quay lại | Ảnh được ghép đúng draft nếu chọn; hủy không tạo ảnh giả; các ảnh đã lưu còn truy cập được. |
| Chuyển ứng dụng lâu | Lưu nháp → chuyển ứng dụng → quay lại sau thời gian dài | Nếu cần, xác thực lại rồi nạp đúng nháp; làm mới dữ liệu đã hết hạn. |
| Tiến trình bị kết thúc khi ở nền | Lưu thành công → cho app vào nền → giả lập hệ thống hủy tiến trình → mở lại | Bản nháp đã xác nhận lưu còn nguyên; khôi phục bằng dữ liệu bền vững. |
| Mất mạng trong khi gửi | Nhấn Gửi → mất mạng/timeout → quay lại → thử lại | Không báo gửi thành công sai, không tạo bản ghi trùng; có đường kiểm tra/thử lại. |
| Đầy dung lượng trước khi lưu | Nhập thay đổi → gây lỗi ghi bộ nhớ → rời màn hình | Không thông báo lưu thành công; người dùng được hướng dẫn cách khắc phục. |
| Phiên hết hạn khi app ở nền | Lưu nháp → để phiên hết hạn → quay lại | Yêu cầu xác thực; không hiển thị dữ liệu trái quyền; nháp hợp lệ có thể tiếp tục sau xác thực. |
| Quyền camera/thông báo bị thu hồi | Dùng tính năng → đổi quyền trong Settings → quay lại | Luồng cập nhật trạng thái quyền, đưa đường thay thế hoặc hướng dẫn hợp lệ. |
| Hỗ trợ tiếp cận | Bật TalkBack/VoiceOver, cỡ chữ lớn → gián đoạn → quay lại | Nội dung, trạng thái và thao tác tiếp tục đọc được; focus hợp lý. |

### 11.1. Kịch bản Gherkin minh họa

~~~gherkin
Feature: Tiếp tục biên bản sau khi ứng dụng bị gián đoạn

  Scenario: Người dùng tiếp tục sau cuộc gọi
    Given kỹ thuật viên đang chỉnh sửa biên bản kiểm tra A
    And phần nhận xét và ảnh đã được lưu cục bộ thành công
    When một cuộc gọi làm ứng dụng chuyển sang nền
    And kỹ thuật viên quay lại ứng dụng
    Then biên bản A vẫn chứa nhận xét và ảnh đã lưu
    And ứng dụng hiển thị bước phù hợp để tiếp tục công việc
    And không có biên bản trùng được tạo

  Scenario: Tiến trình bị kết thúc khi ứng dụng ở nền
    Given kỹ thuật viên đã nhận xác nhận "Đã lưu trên thiết bị"
    When ứng dụng chuyển sang nền và tiến trình bị hệ điều hành kết thúc
    And kỹ thuật viên mở lại ứng dụng
    Then biên bản đã lưu vẫn có thể mở được
    And trạng thái gửi không tự chuyển thành "Đã đồng bộ"

  Scenario: Nhấn thông báo công việc B trong khi đang sửa A
    Given kỹ thuật viên đang chỉnh sửa biên bản A
    When kỹ thuật viên mở thông báo về công việc B
    Then phần chỉnh sửa của A được bảo toàn theo chính sách lưu
    And ứng dụng kiểm tra quyền trước khi mở B
    When kỹ thuật viên quay lại danh sách bản nháp
    Then biên bản A có thể được tiếp tục

  Scenario: Phản hồi gửi bị mất trong lúc chuyển ứng dụng
    Given biên bản A đã được lưu cục bộ
    When ứng dụng gửi A và máy chủ nhận yêu cầu
    And phản hồi bị mất do mạng gián đoạn
    And kỹ thuật viên quay lại rồi thử gửi lại
    Then yêu cầu dùng định danh ổn định để không tạo biên bản trùng
    And trạng thái hoàn tất chỉ hiển thị sau khi được xác nhận
~~~

Nếu dự án sử dụng công cụ kiểm thử tự động, cần phân biệt việc mô phỏng **Activity/scene bị tạo lại** với **process death thực sự**; một bài thử chỉ xoay màn hình hoặc đẩy app vào nền không đủ chứng minh dữ liệu vẫn tồn tại sau khi tiến trình bị hệ điều hành kết thúc. Thực hiện trên thiết bị Android và iOS thuộc ma trận hỗ trợ, không chỉ trên một trình giả lập.

### 11.2. Cách tổ chức kiểm thử

Chia theo mức độ rủi ro, thiết bị và điều kiện:

1. **Luồng thuận lợi:** tạo bản nháp, lưu, gửi và xem trạng thái khi mạng ổn định.
2. **Gián đoạn ngắn:** bảng thông báo, cuộc gọi, khóa/mở màn hình, điều hướng đến app khác rồi quay lại.
3. **Gián đoạn dài:** phiên hết hạn, dữ liệu công việc thay đổi, thiết bị khởi động lại, ứng dụng cập nhật phiên bản.
4. **Tác nhân hệ thống:** tiến trình bị kill, thiếu bộ nhớ/dung lượng, quyền bị từ chối, hệ điều hành trì hoãn công việc nền.
5. **Bất thường mạng và dữ liệu:** mất mạng, retry, phản hồi đến trễ, xung đột, nhiều yêu cầu có cùng định danh.
6. **Khả năng tiếp cận và riêng tư:** trình đọc màn hình, cỡ chữ lớn, ảnh xem trước khi chuyển app, thông báo trên màn hình khóa.

Không cần thử mọi tổ hợp có thể có; chọn các cặp có rủi ro cao dựa trên hành trình, ma trận thiết bị và hậu quả thất bại. Những luồng gây mất dữ liệu, gửi trùng hoặc lộ thông tin nên được xem là **điều kiện chặn phát hành** nếu chưa đạt.

## 12. Đo chất lượng trải nghiệm khôi phục

Chỉ số về gián đoạn cần xác định rõ **sự kiện, tử số/mẫu số, thời gian và giới hạn quan sát**. Một số thước đo hữu ích:

| Chỉ số | Cách diễn giải/định nghĩa gợi ý | Lưu ý khi đo |
|---|---|---|
| Tỷ lệ tiếp tục tác vụ sau gián đoạn | Số lượt quay lại tiếp tục được tác vụ hợp lệ / tổng số lượt quay lại tác vụ bị gián đoạn quan sát được | Cần xác định thế nào là “tiếp tục”, loại bỏ trường hợp người dùng chủ động hủy. |
| Tỷ lệ mất nháp | Số lượt có dữ liệu được xác nhận lưu nhưng không khôi phục được / tổng lượt có bản nháp đã xác nhận lưu | Đây là chỉ số rủi ro cao; cần bổ sung kiểm thử vì sự kiện client có thể không được gửi. |
| Thời gian tiếp tục (time to resume) | Khoảng từ khi app sẵn sàng tương tác lại đến khi người dùng tiếp tục bước còn dở | Phân tích p50/p95 theo thiết bị, phiên bản và hành trình. |
| Tỷ lệ gửi trùng | Số giao dịch bị tạo trùng ngoài ý muốn / tổng giao dịch hợp lệ | Đo ở máy chủ; UI không đủ quan sát toàn bộ vấn đề. |
| Tỷ lệ hiểu đúng trạng thái | Tỷ lệ người thử có thể nói chính xác báo cáo đang lưu cục bộ, chờ hay đã gửi | Nên kiểm tra bằng tác vụ nghiên cứu UX, không suy ra chỉ từ log. |
| Số bước phải làm lại | Số trường hoặc bước người dùng phải nhập lại sau gián đoạn | Dùng quan sát tác vụ và phản hồi người dùng; tránh thu nội dung nhạy cảm. |

Ví dụ công thức:

~~~text
Tỷ lệ tiếp tục (%) =
    số lượt quay lại tiếp tục được tác vụ
    / tổng số lượt quay lại tác vụ bị gián đoạn hợp lệ × 100
~~~

Các ngưỡng chấp nhận cần được thống nhất từ mức quan trọng của tác vụ và dữ liệu thử nghiệm. **Không đưa các con số minh họa thành chuẩn bắt buộc cho mọi ứng dụng**. Hệ thống theo dõi phải phân biệt người dùng thực sự quay lại với trường hợp ứng dụng bị đóng mà không có sự kiện quay lại; khi mất mạng, log gửi trễ có thể làm lệch thứ tự sự kiện.

Không ghi nội dung biểu mẫu, mã xác thực, token, ảnh, dữ liệu cuộc gọi hoặc thông tin nhạy cảm vào analytics chỉ để đo khả năng khôi phục. Có thể ghi mã sự kiện và trạng thái chung như “draft_saved”, “resume_attempted”, “resume_succeeded”, “sync_confirmed” khi có cơ sở thu thập hợp lệ.

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ lưu nội dung khi người dùng bấm “Hoàn tất” | Cuộc gọi hoặc OS kill có thể làm mất toàn bộ dữ liệu nhập dở | Xác định chính sách lưu nháp trong lúc thao tác, lưu bền vững đúng thời điểm. |
| Giả định callback rời app luôn chạy | Dữ liệu biến mất khi tiến trình bị hệ điều hành kết thúc | Ghi dữ liệu theo sự kiện nghiệp vụ; đọc lại từ nguồn bền vững khi mở app. |
| Dùng bộ nhớ UI làm nguồn dữ liệu duy nhất | Màn hình tạo lại thì mất ảnh/nội dung | Phân biệt UI state và dữ liệu nghiệp vụ cần lưu. |
| Cứ quay lại là tự gửi lại yêu cầu | Có thể tạo đơn/báo cáo trùng | Dùng mã yêu cầu ổn định, kiểm tra trạng thái máy chủ và retry an toàn. |
| Hiển thị “Đã gửi” khi mới lưu cục bộ | Người dùng rời hiện trường và tưởng nhiệm vụ đã hoàn tất | Tách trạng thái “Đã lưu trên thiết bị” và “Đã đồng bộ”. |
| Chạm thông báo là bỏ dở màn hình cũ | Người dùng khó tìm lại bản nháp | Bảo toàn tác vụ trước khi điều hướng, có lối quay lại nháp rõ ràng. |
| Chỉ kiểm thử trên một OS / một máy | Bỏ qua khác biệt vòng đời, quyền, đa nhiệm, background | Dùng ma trận Android/iOS và tình huống foreground/background/process death. |
| Giữ dữ liệu nhạy cảm vô thời hạn chỉ để tiện quay lại | Rủi ro lộ thông tin hoặc truy cập sai tài khoản | Đặt chính sách lưu/xóa, bảo vệ storage và xác thực lại theo rủi ro. |
| Dùng thông báo đẩy như bảo đảm đồng bộ chạy | Người dùng có thể không nhận thông báo và tác vụ nền có thể bị hoãn | Kiểm tra trạng thái thật khi app mở, cung cấp cách thử lại phù hợp. |

## 14. Bài thực hành: thiết kế trải nghiệm không bị mất công việc

**Bối cảnh giả định:** Một ứng dụng Android/iOS cho phép nhân viên bán hàng tạo đơn hàng tại điểm bán. Người dùng điền thông tin khách hàng, thêm ba sản phẩm, giảm giá và ghi chú; điện thoại có thể nhận cuộc gọi, mở ứng dụng nhắn tin hoặc bị mất mạng khi gửi đơn. Một số đơn cần quản lý duyệt, nên “đã lưu”, “đã gửi”, “đã duyệt” là các mốc khác nhau.

**Yêu cầu thực hành:**

1. Vẽ một journey map ngắn gồm các giai đoạn: chuẩn bị đơn, nhập sản phẩm, kiểm tra, gửi, theo dõi kết quả. Chỉ ra ít nhất ba điểm dễ bị gián đoạn và hậu quả có thể xảy ra.
2. Liệt kê dữ liệu nào cần **lưu bền vững**, dữ liệu nào chỉ cần **khôi phục giao diện** và dữ liệu nào phải **đối chiếu với máy chủ**.
3. Vẽ user flow gồm ít nhất bốn nhánh: cuộc gọi trong lúc nhập, nhấn thông báo đơn khác, tiến trình bị OS kill sau khi lưu, mất mạng khi gửi.
4. Viết thông điệp tương ứng với các trạng thái **đang chỉnh sửa, đã lưu trên máy, chờ gửi, đã gửi, đã duyệt**; tránh dùng trạng thái thành công không đúng.
5. Viết ít nhất ba kịch bản nghiệm thu trên Android/iOS, trong đó phải có kiểm tra chống gửi trùng và thử nghiệm khôi phục sau khi tiến trình bị kết thúc.
6. Nêu hai chỉ số theo dõi sau phát hành, ghi đầy đủ định nghĩa sự kiện, mẫu số và giới hạn quan sát.

### Gợi ý tự đối chiếu

- Một đơn **đã lưu cục bộ** chưa chắc đã **được máy chủ chấp nhận**; một đơn **được chấp nhận** chưa chắc đã **được quản lý duyệt**.
- Nếu cuộc gọi xảy ra sau khi người dùng đã nhập sản phẩm, phần nội dung được xác nhận lưu phải còn khi quay lại; nếu chỉ có dữ liệu UI chưa lưu, thiết kế cần nêu rõ khả năng mất dữ liệu và cơ chế giảm rủi ro.
- Nếu máy chủ đã tạo đơn nhưng phản hồi thất lạc, retry phải dùng định danh ổn định để tránh hai đơn cho cùng một yêu cầu.
- Nếu người dùng nhấn thông báo về đơn B lúc đang sửa A, cần giữ A, kiểm tra quyền của B và hỗ trợ quay lại A.
- Khi phiên hết hạn, yêu cầu đăng nhập lại có thể cần thiết; không được bỏ qua kiểm tra quyền để phục hồi tiện hơn.
- Đối với đơn có giá/hàng tồn kho thay đổi theo thời gian, khôi phục giao diện phải kèm bước xác minh lại các dữ liệu đã hết hiệu lực.

## 15. Kết luận

Thiết kế cho gián đoạn là một phần cốt lõi của UX di động: **bảo vệ nỗ lực người dùng, khôi phục ngữ cảnh, báo đúng trạng thái và cung cấp đường tiếp tục an toàn**. Cuộc gọi, thông báo và chuyển ứng dụng là những tình huống có thể dự kiến trong hành trình sử dụng Android/iOS. Khi các hành vi này được mô tả thành trạng thái, luồng khôi phục, quy tắc lưu trữ và kịch bản kiểm thử, nhóm thiết kế, kỹ sư SDK gốc hoặc đa nền tảng, backend và QA có cùng tiêu chuẩn để xây dựng trải nghiệm đáng tin cậy.
