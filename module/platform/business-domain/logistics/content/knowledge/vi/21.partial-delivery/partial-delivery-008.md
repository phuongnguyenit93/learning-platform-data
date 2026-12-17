# Quyết định giữ giao tiếp hay chuyển hoàn phần còn lại

> **Trọng tâm bài học:** Quyết định giao tiếp, giữ chờ hay chuyển hoàn phải áp dụng cho đúng phần hàng chưa bàn giao, không áp một kết quả chung cho cả vận đơn. **Nguyên tắc cốt lõi:** Chỉ phát hành công việc khi đã kiểm chứng hàng, quyền quyết định, hạn thực hiện và COD; lệnh trên hệ thống không thay thế bằng chứng bàn giao vật lý.

## Mục tiêu học tập

- Phân biệt phạm vi đơn hàng, vận đơn, kiện hàng và lần giao khi xác định phần còn lại sau giao một phần.
- Lập bảng quyết định giao tiếp, giữ chờ có hạn, chuyển hoàn hoặc khóa xác minh dựa trên bằng chứng và thẩm quyền.
- Tính số COD phải thu ở lượt giao tiếp và khoản lệch bàn giao tiền mà không bù chéo sang kiện khác.
- Đặc tả điều kiện xét lại quyết định khi quét trùng, dữ liệu đến muộn, thiết bị mất kết nối hoặc lỡ chuyến cuối.
- Kiểm chứng tiêu chí nghiệm thu về tính duy nhất của công việc có hiệu lực, trách nhiệm giữ hàng và kết quả đối soát.

Sau khi một phần hàng đã được giao thành công, phần còn lại không tự động trở thành hàng hoàn. Doanh nghiệp cần quyết định từng phần hàng còn trách nhiệm vận chuyển: tiếp tục giao, giữ tại điểm tác nghiệp để chờ một điều kiện cụ thể, chuyển hoàn, hay tạm khóa để xác minh. Quyết định này phải nối được ba câu hỏi: **hàng nào còn lại, ai đang giữ hàng, và căn cứ nào cho phép bước tiếp theo**.

Bài học tập trung vào phân tích nghiệp vụ logistics từ nhật ký quét mã, bằng chứng giao hàng và bảng kê thu hộ. Các thời hạn, số lần giao và số tiền trong ví dụ là giả định học tập, không phải chính sách mặc định của mọi hãng vận chuyển.

## 1. Xác định đúng đối tượng ra quyết định

### 1.1. Không dùng trạng thái đơn hàng thay cho trạng thái phần hàng

| Đối tượng | Ý nghĩa trong quyết định | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Nhu cầu mua bán, có các dòng hàng và số lượng | Thấy một dòng đã giao rồi đóng toàn bộ đơn |
| Kiện hàng | Đơn vị vật lý được quét, lưu kho, xếp tuyến và bàn giao | Chuyển hoàn cả đơn trong khi chỉ một kiện bị từ chối |
| Vận đơn | Hồ sơ dịch vụ vận chuyển, liên kết hàng và các chặng theo mô hình của doanh nghiệp | Mặc định mỗi đơn chỉ có một vận đơn hoặc mỗi vận đơn chỉ có một kiện |
| Lần giao | Một lần thực hiện việc giao theo tiêu chí đã định nghĩa | Tính mỗi lần quét hoặc mỗi lần đồng bộ là một lần giao mới |
| Phần hàng còn lại | Các kiện hoặc đơn vị hàng chưa bàn giao thành công, còn trong phạm vi xử lý | Lấy toàn bộ hàng ban đầu làm cơ sở tính lại COD sau khi đã giao một phần |

Một vận đơn có thể gồm nhiều kiện. Sau một lần giao, kiện A đã có bằng chứng giao hợp lệ, kiện B chưa gặp được người nhận và kiện C bị từ chối. B có thể được giữ để giao tiếp còn C được chuyển hoàn, nếu hợp đồng cho phép xử lý tách biệt. Trạng thái tổng hợp của vận đơn lúc này không thể chỉ là “giao thất bại”.

Phải xác định được đơn vị nhỏ nhất mà vận hành thực sự kiểm soát được:

- Nếu chính sách chỉ cho giao nguyên kiện, ra quyết định ở cấp kiện.
- Nếu cho phép giao một phần bên trong kiện, phải có quyền mở/tách, mã theo dõi phần mới, số lượng, tình trạng hàng và biên bản đóng gói lại. Không dùng một dòng ghi chú để thay cho việc nhận diện hàng vật lý.
- Nếu phần còn lại bắt buộc đi cùng nhau, ghi rõ ràng buộc nhóm. Không tự tách một bộ hàng hoặc gỡ ràng buộc chỉ để hoàn thành tuyến.

### 1.2. Định nghĩa “còn lại” theo sổ hàng có thể đối chiếu

Với một phạm vi không phát sinh thêm hoặc điều chỉnh hàng, tại một thời điểm chốt:

```text
Số lượng đã nhận vào phạm vi
= Đã bàn giao hợp lệ cho người nhận
+ Chưa bàn giao và còn phải xử lý
+ Đã khép trách nhiệm bằng kết quả khác có chứng từ
```

Trong nhóm chưa bàn giao, phải phân biệt ít nhất: hàng đã xác nhận đang giữ, hàng đang trên chặng chưa kết thúc và hàng chưa xác định được vị trí. Không cộng cùng một kiện vào cả “đang giao” và “đang lưu kho”. Các sự kiện quét là bằng chứng về vị trí, không phải các bản sao số lượng.

Hàng chưa xác định được vị trí không được ghi nhận như đã nhập kho hoàn. Hàng đã giao rồi mà khách muốn trả lại phải đi theo quy trình thu hồi/đổi trả được phê duyệt riêng, không được sửa ngược thành “phần còn lại chưa giao”.

## 2. Chuẩn bị một hồ sơ đủ để quyết định

Không nên bắt nhân viên điều phối đọc toàn bộ lịch sử rồi tự suy luận trong đầu. BA cần xác định một hồ sơ phần còn lại, có thể dựng lại từ các bằng chứng nguồn.

| Nhóm dữ liệu | Nội dung tối thiểu | Dùng để làm gì |
|---|---|---|
| Định danh | Mã đơn, vận đơn, kiện hoặc phần tách, dòng hàng, số lượng, phiên bản cấu trúc kiện | Biết chính xác quyết định tác động tới hàng nào |
| Kết quả giao đã có | Lần giao, phần đã nhận, thời điểm, POD, lý do phần chưa nhận | Không giao hoặc thu tiền lại cho phần đã xong |
| Hiện diện và trách nhiệm | Vị trí được xác nhận gần nhất, người/đơn vị giữ, các bàn giao chưa đối ứng | Chỉ giao việc cho nơi có thể thực hiện và truy trách nhiệm khi lệch |
| Lịch sử giao | Số lần giao hợp lệ, các lý do thất bại, lịch hẹn đã xác nhận | Xác định còn cơ hội giao hay đã chạm giới hạn |
| Cam kết dịch vụ | Hạn giao, hạn giữ, mốc ra quyết định, lịch vận hành, giới hạn số lần giao | Không giữ hàng vô thời hạn hoặc hứa lịch không thể làm |
| Chỉ dẫn có thẩm quyền | Người gửi cho phép tách/hoàn, yêu cầu người nhận, phạm vi quyền, thời hạn hiệu lực | Phân biệt mong muốn của khách với lệnh vận chuyển hợp lệ |
| Tiền và chứng từ | COD phân bổ, tiền đã thu, phiếu thu, điều chỉnh được duyệt, bảng kê và tiền đã nộp | Không thu trùng, không hoàn hàng nhưng bỏ quên chênh lệch tiền |
| Chất lượng dữ liệu | Sự kiện chưa đồng bộ, quét trùng, mốc sai thứ tự, POD tranh chấp | Biết khi nào phải xác minh trước khi quyết định |

### Bằng chứng nào được dùng khi nguồn mâu thuẫn?

Không áp dụng quy tắc “bản cập nhật đến sau cùng luôn đúng”. Một dòng trạng thái gửi muộn có thể mô tả sự việc xảy ra từ trước. Cần phân biệt:

- **Thời điểm xảy ra:** lúc quét, bàn giao hoặc thu tiền tại hiện trường.
- **Thời điểm nhận dữ liệu:** lúc hệ thống nhận bản ghi.
- **Thời điểm quyết định:** lúc người có quyền duyệt tiếp tục giao hay chuyển hoàn.

Ví dụ, lúc 16:00 hệ thống nhận POD được ghi lúc 14:20, trong khi 15:00 điều phối đã yêu cầu chuyển hoàn. Đây là xung đột phải đối chiếu, không phải lý do tự xóa POD hoặc tự tiếp tục thực thi lệnh hoàn. Cần kiểm tra phần hàng trong POD, độ hợp lệ của bằng chứng, thời điểm bàn giao vật lý và lệnh nào đã thực sự được thực hiện.

Tình trạng mất kết nối cần có cờ rõ ràng: thiết bị nào còn chưa đồng bộ, thời điểm đồng bộ gần nhất, phạm vi hàng bị ảnh hưởng. Khi chưa đủ bằng chứng để khẳng định phần còn lại, có thể khóa điều chuyển đối với phạm vi nghi vấn và giao người xác minh; không chờ mọi dữ liệu của toàn mạng rồi mới xử lý những kiện đã rõ.

## 3. Cây quyết định: điều kiện cứng trước, tối ưu vận hành sau

### 3.1. Bốn kết quả nghiệp vụ khác nhau

1. **Tiếp tục giao:** đã đủ điều kiện để lập công việc giao tiếp theo, có lịch hoặc cửa sổ thực hiện cụ thể.
2. **Giữ chờ có hạn:** hàng còn đủ điều kiện giao, nhưng đang chờ một việc được nêu tên, có người phụ trách và hạn xử lý. Đây không phải một kết quả cuối cùng.
3. **Chuyển hoàn:** có căn cứ và thẩm quyền dừng giao phần hàng xác định, chuyển sang luồng vận chuyển về điểm hoàn đã được duyệt.
4. **Khóa để xác minh:** chưa thể quyết định an toàn vì hàng, tiền hoặc bằng chứng đang mâu thuẫn. Phải tạo việc xác minh thay vì ghi “giao lại” để làm sạch danh sách tồn.

“Giữ giao tiếp” trong bài này bao gồm tiếp tục giao và giữ chờ có hạn để giao tiếp. Hai trạng thái vẫn cần tách khi thiết kế màn hình và báo cáo: một kiện đã sẵn sàng ra tuyến khác với một kiện đang đợi người gửi phản hồi.

### 3.2. Thứ tự kiểm tra đề xuất

```mermaid
flowchart TD
    A["Nhận diện phần hàng và đối chiếu bằng chứng"] --> B{"Đã bàn giao hợp lệ?"}
    B -->|Có| C["Loại khỏi phạm vi giao hoặc hoàn còn lại"]
    B -->|Chưa| D{"Thiếu hàng, hư hỏng hoặc dữ liệu xung đột?"}
    D -->|Có| E["Khóa phạm vi bị ảnh hưởng và giao việc xác minh"]
    D -->|Không| F{"Có lệnh dừng hợp lệ hoặc hết điều kiện giao?"}
    F -->|Có| G["Xét chuyển hoàn theo thẩm quyền"]
    F -->|Không| H{"Kế hoạch giao khả thi và COD rõ?"}
    H -->|Có| I["Lập công việc giao tiếp đúng phạm vi"]
    H -->|Chưa| J{"Có điều kiện chờ cụ thể trong hạn?"}
    J -->|Có| K["Giữ chờ có hạn và gán người xử lý"]
    J -->|Không| G
    G --> L{"Đã đủ quyền hoàn và đường hoàn hợp lệ?"}
    L -->|Có| M["Duyệt đổi luồng và chờ bàn giao thực tế"]
    L -->|Chưa| N["Chờ phê duyệt hoặc xác minh điều kiện hoàn"]
    E -->|Có bằng chứng mới| A
    K -->|Đạt điều kiện hoặc tới mốc xét lại| A
```

Cây trên là cấu trúc để đặc tả chính sách, không thay thế hợp đồng. “Hết điều kiện giao” bao gồm hết hạn, hết lượt hoặc tình trạng hàng không phù hợp; nhánh kế hoạch còn kiểm tra lịch tuyến, quyền giao độc lập và nghĩa vụ tiền. Chẳng hạn, chạm hạn giữ có thể cho phép tự động đề nghị hoàn nhưng chưa cho phép xuất kho hoàn nếu dịch vụ yêu cầu người gửi duyệt. Khi đó trạng thái là “chờ phê duyệt hoàn”, không phải “đã hoàn”.

### 3.3. Bảng quy tắc cho phần còn lại

| Điều kiện đã xác nhận | Quyết định ưu tiên | Bằng chứng và kiểm soát cần có |
|---|---|---|
| Người nhận hẹn lại, còn hạn, còn lượt giao, tuyến đáp ứng được | Giao tiếp theo lịch | Lịch hẹn có nguồn xác nhận; người phụ trách; kiểm tra hạn trước khi xuất tuyến |
| Chưa liên hệ được, còn thời gian và chính sách cho phép chờ | Giữ chờ có hạn | Công việc liên hệ, hạn phản hồi, quy tắc khi không có phản hồi |
| Người nhận từ chối riêng một phần, được phép giao tách | Hoàn phần bị từ chối; xét riêng phần còn lại | Mã phần hàng, lý do từ chối, xác nhận theo chính sách, quyền hoàn |
| Người nhận từ chối nhưng hợp đồng yêu cầu người gửi quyết định | Chờ chỉ dẫn có hạn | Yêu cầu xác minh nội bộ; nguồn chỉ dẫn hợp lệ; phương án khi hết hạn |
| Hết số lần giao hợp lệ hoặc không còn khả năng giao trong hạn | Đề nghị hoặc thực hiện chuyển hoàn theo quyền | Cách tính lần giao, mốc hết hạn, quyền gia hạn/hoàn |
| Yêu cầu đổi địa chỉ nằm ngoài phạm vi dịch vụ hiện tại | Chờ duyệt thay đổi hoặc hoàn | Địa chỉ mới được kiểm chứng, phí, thời hạn, phân quyền; không tự sửa tuyến |
| COD phân bổ không rõ hoặc tiền thu khác số phải thu | Khóa bước bị ảnh hưởng và đối soát | Phiếu thu, phân bổ COD, chênh lệch, người xử lý; không tự điều chỉnh giá trị |
| Không tìm thấy kiện theo vị trí ghi nhận | Xác minh hàng thiếu | Quét gần nhất, bàn giao, kiểm đếm; không tạo quét nhập kho hoàn giả |
| Có quét giao thành công và yêu cầu hoàn mâu thuẫn | Khóa điều chuyển, đối chiếu POD | Xác minh đúng kiện, thời gian và bàn giao thực tế trước khi phát hành việc mới |

Một lần gọi không nghe máy chưa đương nhiên là một lần giao thất bại. Doanh nghiệp phải định nghĩa thế nào là một lần giao hợp lệ, chẳng hạn có phân công tuyến, có thực hiện đến điểm giao theo yêu cầu dịch vụ và có bằng chứng lý do. Không tự dùng số bản ghi sự kiện để đếm lượt giao.

### 3.4. Khi nào nên chọn giao tiếp?

Chỉ chọn khi đồng thời thỏa các điều kiện liên quan:

- Phần hàng được phép giao độc lập, đủ nhận diện và có tình trạng phù hợp.
- Có người/điểm giữ hàng được xác nhận hoặc chặng bàn giao hợp lệ sẽ kết thúc đúng kế hoạch.
- Không có lệnh dừng giao, hoàn hoặc khóa đang hiệu lực trên cùng phần hàng.
- Còn hạn, còn lượt giao và có năng lực thực hiện thực tế.
- Người nhận, địa chỉ và lịch hẹn đạt yêu cầu xác nhận của dịch vụ.
- Số phải thu cho lần giao mới xác định được, không bao gồm khoản đã thu hợp lệ.

Nếu cần thêm một hành động để đáp ứng điều kiện, ghi “giữ chờ” cùng công việc đó thay vì đưa thẳng hàng ra tuyến. Ví dụ: cần người gửi duyệt giảm COD trước 11:00, điều phối kiểm tra lại trước 11:30, chuyến cuối xuất lúc 12:00. Không có phê duyệt thì không được tự thu ít hơn.

### 3.5. Khi nào nên chọn hoàn?

Hoàn là lựa chọn phù hợp khi có căn cứ dừng giao và đường hoàn hợp lệ: yêu cầu có thẩm quyền, từ chối theo điều khoản, hết điều kiện dịch vụ hoặc không còn lịch giao khả thi trong giới hạn cho phép. Cần chốt:

- Mã hàng và số lượng được hoàn; phần đã giao nằm ngoài phạm vi này.
- Điểm nhận hoàn, bên chịu phí và chứng từ phải đi kèm theo thỏa thuận.
- Thời điểm lệnh có hiệu lực và người duyệt.
- Cách hủy các việc giao chưa thực hiện, giữ lại lịch sử các lần đã thực hiện.
- Mốc bàn giao hàng sang chặng hoàn và người chịu trách nhiệm tiếp theo.

Không chọn hoàn chỉ vì tuyến đang đầy khi vẫn còn phương án dịch vụ đã cam kết và chưa được phép thay đổi. Ngược lại, không giữ giao tiếp chỉ để tránh chỉ tiêu hoàn nếu đã hết thời gian, khách đã từ chối hợp lệ hoặc hàng không còn đủ điều kiện.

### 3.6. Chi phí chỉ so sánh các phương án đã hợp lệ

Sau khi loại các phương án vi phạm điều kiện cứng, điều phối có thể so sánh chi phí tăng thêm và khả năng thành công. Ví dụ: một lượt giao lại cần thêm nhân lực, vận chuyển và lưu kho; hoàn cũng có chi phí gom hàng, vận chuyển về và xử lý nhận hoàn.

Phải thống nhất góc nhìn so sánh: chi phí của đơn vị vận chuyển hay tổng chi phí được các bên thỏa thuận. Không coi toàn bộ COD là doanh thu của hãng vận chuyển. Chi phí đã phát sinh không phải lý do duy nhất để tiếp tục giao; trọng tâm là nghĩa vụ dịch vụ và chi phí, lợi ích còn có thể thay đổi từ thời điểm quyết định.

Nếu dùng một điểm đánh giá khả năng giao thành công, điểm đó chỉ hỗ trợ điều phối. Điểm thấp không tự tạo quyền hủy dịch vụ hoặc tự thay thế chỉ dẫn người gửi.

## 4. Đặc tả quyết định và thực thi theo trách nhiệm bàn giao

### 4.1. Bản ghi quyết định phải có phạm vi và phiên bản

Một bản ghi quyết định nên đủ để trả lời sau này “ai quyết gì, dựa trên dữ liệu nào”. Ví dụ cấu trúc nghiệp vụ:

```text
Mã quyết định: QD-208-02
Phạm vi: vận đơn VD-208, kiện K2, số lượng 1
Kết quả: GIỮ CHỜ GIAO TIẾP
Căn cứ: hẹn lại hợp lệ, còn 1 lượt, còn hạn giữ
Việc phải làm: xác nhận hiện diện tại bưu cục, lập lượt giao L2
Hạn thực hiện: D2 17:00; mốc rà soát: D2 11:00
Người chịu trách nhiệm: điều phối bưu cục phát
Bằng chứng tham chiếu: lịch hẹn HN-02, lần giao L1, quét nhận về BC-02
Chính sách áp dụng: CS-GMP phiên bản 3
Phiên bản dữ liệu phần hàng lúc duyệt: 7
Điều kiện xét lại: khách đổi ý, có POD bổ sung, lệch hàng/tiền, lỡ chuyến cuối
```

Các trường này không bắt buộc xuất hiện như một biểu mẫu dài trên thiết bị của shipper. Chúng là yêu cầu để hệ thống và quy trình giữ được dấu vết quyết định.

Khi có dữ liệu mới làm thay đổi căn cứ, quyết định cũ phải được thay thế hoặc hủy có lý do. Không sửa đè khiến mất lịch sử. Nếu hai người cùng quyết định giao tiếp và hoàn cùng một kiện, chỉ một quyết định có hiệu lực; quyết định còn lại phải bị từ chối hoặc đưa về kiểm tra lại dữ liệu mới nhất.

### 4.2. Phân tách quyết định thương mại với thao tác vận hành

| Vai trò | Trách nhiệm điển hình cần chốt trong quy trình |
|---|---|
| Nhân viên giao hàng | Ghi đúng kết quả từng phần, tiền thực thu và bằng chứng; bảo quản, bàn giao hàng chưa giao |
| Điều phối phát | Kiểm tra tính khả thi, xếp lượt giao tiếp hoặc đề nghị hoàn theo quyền |
| Kho/bưu cục | Quét nhận thực tế, kiểm đếm, xác nhận tình trạng và xuất đúng luồng đã được duyệt |
| Bộ phận được ủy quyền xử lý yêu cầu | Tiếp nhận, xác minh chỉ dẫn từ người gửi/người nhận theo hợp đồng |
| Đối soát COD | Xác minh số phải thu, đã thu, đã nộp và các khoản chênh lệch |
| Người có quyền phê duyệt ngoại lệ | Duyệt gia hạn, thay đổi phạm vi hoặc hoàn ngoài điều kiện tự động; nêu thời hạn và lý do |

Đây là khung phân công. BA phải xác nhận tên vai trò và hạn mức quyền thực tế tại doanh nghiệp. Người nhận được quyền chọn lại lịch chưa chắc có quyền thay số tiền thu hộ; shipper có thể ghi nhận từ chối nhưng chưa chắc có quyền hủy toàn bộ dịch vụ.

### 4.3. Không nhập nhằng các mốc chuyển hoàn

| Mốc | Điều đã xảy ra | Điều chưa được phép suy ra |
|---|---|---|
| Hoàn được duyệt | Được phép đổi luồng cho phần hàng chỉ định | Hàng đã về kho hoặc đã về người gửi |
| Bưu cục đã nhận hàng chưa giao | Bưu cục kiểm nhận thực tế và nhận trách nhiệm | Người gửi đã nhận lại hàng |
| Đã xuất chặng hoàn | Hàng được bàn giao theo bảng kê hoàn | Chặng hoàn đã kết thúc |
| Điểm nhận hoàn xác nhận | Đã có bằng chứng nhận đúng hàng, số lượng, tình trạng | COD đã đối soát xong nếu còn tiền thu từ phần đã giao |

Một lệnh hoàn không làm thay đổi vị trí vật lý. Khi hàng còn trên xe của shipper, phải có bước nhận về và bàn giao thực tế hoặc một luồng bàn giao trực tiếp được doanh nghiệp cho phép, có đủ hai đầu xác nhận. Không tạo một quét kho giả để “đi tắt” trạng thái.

Nếu người nhận đổi ý trước khi hàng rời bưu cục, việc dừng hoàn cần theo quyền và kiểm tra lại hạn giao, COD, lịch tuyến. Nếu kiện đã sang chặng hoàn, cần phối hợp thu hồi lệnh và xác nhận điểm có thể chặn hàng. Không chỉ đổi nhãn trên màn hình rồi kỳ vọng xe tự quay lại.

## 5. Giữ đúng tiền thu hộ khi phần còn lại đi theo hai hướng

### 5.1. Chốt quy tắc phân bổ trước khi cho giao một phần

COD cần được phân bổ theo thỏa thuận có thể kiểm tra: theo dòng hàng, theo kiện hoặc theo cấu phần tiền được duyệt. Không mặc định chia đều theo số kiện. Chiết khấu, phí thu người nhận và phí dịch vụ có thể có quy tắc riêng; đặc tả phải nêu khoản nào thu ở lần giao nào và ai có quyền điều chỉnh.

Một bảng kiểm soát theo phạm vi COD ban đầu có thể theo dõi:

```text
COD được yêu cầu ban đầu
+ Điều chỉnh được duyệt, có dấu cộng hoặc trừ
= COD phân bổ cho phần còn dự kiến giao
+ COD phân bổ cho phần đã giao
+ COD phân bổ cho phần đã hủy yêu cầu thu do chuyển hoàn/khép xử lý
```

Đây là phân bổ nghĩa vụ thu, chưa chứng minh tiền thực tế đã thu đủ. Cần đối chiếu riêng:

```text
COD phân bổ cho phần đã giao - Tiền thu thực tế hợp lệ
= Chênh lệch thu của phần đã giao

Tiền thu thực tế - Tiền đã nộp/chuyển được xác nhận
= Tiền còn phải bàn giao/đối soát theo phạm vi bảng kê
```

Nếu có hoàn tiền, bù trừ hoặc khoản ngoài COD, phải mở rộng công thức và tách các khoản đó rõ ràng, không âm thầm gộp vào “đã nộp”.

### 5.2. Ví dụ một phần hàng hoàn nhưng tiền cũ vẫn phải nộp

Giả định vận đơn VD-208 có ba kiện hàng thông thường, mỗi kiện giao nguyên vẹn, được phép xử lý độc lập. Tổng COD là 1.600.000 đồng, không có phí thu thêm hay điều chỉnh:

| Kiện | COD phân bổ | Kết quả sau L1 | Nhánh quyết định |
|---|---:|---|---|
| K1 | 600.000 đồng | Đã giao, POD hợp lệ, thu đủ 600.000 đồng | Không nằm trong phạm vi phần còn lại |
| K2 | 450.000 đồng | Chưa giao, người nhận hẹn D2 | Xét giao tiếp |
| K3 | 550.000 đồng | Từ chối trước bàn giao | Xét chuyển hoàn |
| **Tổng** | **1.600.000 đồng** | | |

Sau khi duyệt giao tiếp K2 và hoàn K3:

- Lượt giao mới của K2 chỉ được yêu cầu thu 450.000 đồng.
- Không thu lại 600.000 đồng của K1; không đưa 550.000 đồng của K3 vào tiền phải thu ở K2.
- 550.000 đồng được loại khỏi nghĩa vụ thu tương lai theo quyết định chuyển hoàn có hiệu lực, nhưng không được ghi là đã thu hoặc đã hoàn tiền.
- 600.000 đồng thực thu của K1 vẫn phải được nộp và đối soát dù K2, K3 chưa hoàn tất.

Nếu bảng kê nộp tiền của L1 chỉ có 580.000 đồng thì chênh lệch bàn giao tiền là 20.000 đồng. Không sửa COD K1 xuống 580.000 đồng, không chuyển 20.000 đồng sang K2 và không coi K3 đang hoàn là lời giải cho chênh lệch này.

Việc K2 có được tiếp tục giao khi tiền L1 đang chênh lệch phụ thuộc chính sách kiểm soát rủi ro, quyền được giao tiếp và khả năng tách trách nhiệm. Hệ thống phải nêu rõ “khóa phần nào, khóa bước nào, ai mở khóa”. Không tự khóa toàn bộ mạng lưới hoặc tự bỏ qua chênh lệch.

## 6. Sản phẩm mẫu: từ L1 đến khép hai nhánh xử lý

### 6.1. Chính sách giả định của tình huống

Dùng các kiện và số tiền ở mục 5. D1 và D2 là hai ngày làm việc liên tiếp, cùng múi giờ Việt Nam. Quy ước riêng cho tình huống:

- Tối đa hai lần giao hợp lệ cho mỗi kiện. L1 là lần hợp lệ đầu tiên của K2.
- Hạn xử lý giao tiếp K2 là D2 lúc 17:00. Để có thể hoàn thành trước hạn, chuyến cuối nhận hàng tại bưu cục lúc 14:00 D2.
- Người nhận đã xác nhận có thể nhận K2 trong khoảng 15:00–17:00 D2; điều phối đã xác nhận tuyến đáp ứng được khoảng này.
- Người gửi đã cho phép hoàn từng kiện bị từ chối trước bàn giao. K3 được xác nhận từ chối hợp lệ, không tranh chấp.
- K2 và K3 nguyên vẹn, đã được bưu cục quét nhận lại, kiểm đếm đủ cuối D1. Không còn thiết bị chưa đồng bộ liên quan.
- COD được kiểm tra như bảng ở mục 5; tại thời điểm ra quyết định, tiền 600.000 đồng của K1 đã được nộp và xác nhận đủ.

### 6.2. Quyết định lúc cuối D1

**K2: giữ để giao tiếp, không chuyển hoàn cùng K3.** Còn một lần giao hợp lệ, còn thời gian, có lịch hẹn và hàng sẵn ở bưu cục. Giao điều phối lập L2, thu 450.000 đồng, đặt mốc kiểm tra việc phân công và chuẩn bị xuất hàng trước chuyến cuối.

**K3: chuyển luồng hoàn theo quyền đã có.** Lập quyết định đúng K3, loại K3 khỏi danh sách giao tiếp, tạo bảng kê hoàn và chỉ chuyển mốc trách nhiệm khi có bàn giao thực tế. Tiếp tục theo dõi đến bằng chứng nhận hoàn; không đóng ngay khi phát sinh lệnh.

**K1: giữ nguyên kết quả đã giao.** POD và tiền thu thuộc L1 không bị thay đổi bởi các nhánh sau đó.

### 6.3. Các sự kiện mới làm thay đổi quyết định

| Sự kiện mới | Phản ứng đúng |
|---|---|
| D2 10:00, người nhận xác nhận vẫn nhận K2 như hẹn | Tiếp tục kế hoạch; không tính xác nhận này là lần giao thứ hai |
| D2 11:00, phát hiện K2 không nằm ở vị trí lưu kho | Khóa xuất K2, truy quét và bàn giao, giao người kiểm đếm; không báo đã hoàn |
| D2 13:00, người nhận từ chối K2 hợp lệ | Dừng việc giao chưa thực hiện, xét chuyển hoàn theo quyền; lưu căn cứ mới |
| D2 sau 14:00, K2 chưa ra chuyến và không có phương án hợp lệ tới kịp 17:00 | Không giữ nhãn “sẽ giao hôm nay”; đề nghị hoàn hoặc xin gia hạn theo đúng quyền |
| D2, K2 giao đủ và có POD, thu đúng 450.000 đồng | Khép K2 ở luồng giao; đối soát tiền L2; không còn K2 trong danh sách hoàn |
| K3 đã xuất hoàn, người nhận yêu cầu giao lại | Kiểm tra khả năng chặn chặng, quyền đổi chỉ dẫn, COD và hạn mới; chưa đủ thì không hứa giao lại |

Điểm cần đặc tả là **mốc kích hoạt xét lại**. Không chỉ tạo một hạn 17:00 rồi chờ đến đúng 17:00 mới phát hiện không còn xe. Mốc 14:00 là ràng buộc khả thi của tuyến trong ví dụ, không phải một hạn giao thay thế.

### 6.4. Đầu ra đặc tả và diễn biến đầu-cuối của nhánh chuẩn

Bảng dưới là đầu ra nghiệp vụ có thể dùng để thống nhất điều phối, kho và đối soát. Dữ liệu đầu vào là hồ sơ cuối D1 ở mục 6.1; các nhánh sự kiện ở mục 6.3 là giả định thay thế, không cộng vào diễn biến chuẩn này.

| Phạm vi | Quyết định và điều kiện phát hành việc | Bàn giao cần ghi nhận | Điều kiện khép luồng hàng và tiền |
|---|---|---|---|
| K1 | Giữ kết quả L1; không sinh việc giao/hoàn mới | POD L1 và phiếu thu tham chiếu đúng K1 | Đã giao 1 kiện; thu và nộp xác nhận 600.000 đồng; không mở lại vì K3 hoàn |
| K2 | Duyệt giao tiếp L2; điều phối kiểm tra sẵn sàng lúc 11:00 D2, xuất kịp chuyến 14:00 | Bảng kê xuất giao có bên nhận trách nhiệm; POD L2 nhận nguyên kiện | Giao trước 17:00 D2, thu 450.000 đồng; đối soát L2 theo bảng kê riêng |
| K3 | Duyệt hoàn đúng 1 kiện theo quyền người gửi; hủy việc giao chưa thực hiện nếu có | Bảng kê xuất hoàn và xác nhận bên nhận chặng; bằng chứng nhận tại điểm hoàn | Khép trách nhiệm hàng khi điểm hoàn nhận đúng 1 kiện; loại 550.000 đồng khỏi nghĩa vụ thu tương lai, không ghi thực thu |

Diễn biến chuẩn giả định bổ sung: lúc 11:00 D2 điều phối xác nhận K2 đủ điều kiện; bưu cục bàn giao K2 lên chuyến 14:00 và L2 giao thành công lúc 16:00, có POD hợp lệ, thu đủ 450.000 đồng. Cuối D2, đối soát xác nhận nộp đủ số tiền L2. K3 được xuất hoàn bằng bảng kê riêng, sau đó điểm hoàn được duyệt xác nhận đã nhận nguyên kiện. Chỉ tại mốc nhận này mới khép trách nhiệm vận chuyển hoàn K3, không dùng mốc xuất bưu cục để thay thế.

Kết quả cuối nhánh chuẩn: **3 kiện ban đầu = 2 kiện đã giao + 1 kiện đã nhận hoàn**. Nghĩa vụ COD **1.600.000 = 1.050.000 đồng cho phần đã giao + 550.000 đồng hủy yêu cầu thu do hoàn**; tiền thực thu và tiền đã nộp được xác nhận cùng bằng **1.050.000 đồng**. Đây là ba phép đối chiếu khác nhau, không gọi 550.000 đồng là tiền đã thu hay tiền đã hoàn trả cho người nhận.

**Tiêu chí nghiệm thu Given–When–Then của sản phẩm mẫu:**

| Mã | Given — trạng thái đầu vào | When — sự kiện | Then — kết quả kiểm chứng được |
|---|---|---|---|
| AC-01 | Cuối D1 đã xác nhận đủ hàng, quyền và COD như mục 6.1 | Điều phối duyệt quyết định cho K2 và K3 | Có đúng một việc giao tiếp K2 thu 450.000 đồng và một việc hoàn K3; K1 không phát sinh việc mới |
| AC-02 | K2 có việc L2, sẵn tại bưu cục; K3 có lệnh hoàn riêng | Kho xác nhận bàn giao từng kiện theo bảng kê tương ứng | Trách nhiệm giữ mỗi kiện chuyển sang đúng bên nhận, không chỉ đổi do lệnh được duyệt; không có việc giao và hoàn đồng thời có hiệu lực trên cùng kiện |
| AC-03 | L2 của K2 đã có POD hợp lệ và phiếu thu 450.000 đồng | Thiết bị gửi lại đúng kết quả và phiếu thu L2 | Vẫn chỉ ghi giao 1 kiện K2, thu 450.000 đồng, một lần L2 hợp lệ; chỉ bổ sung dấu vết nhận lặp |
| AC-04 | K1 và K2 có POD hợp lệ; K3 đã xuất hoàn nhưng điểm hoàn chưa xác nhận nhận | Hệ thống tổng hợp vận đơn | Thể hiện K1, K2 đã giao và K3 đang hoàn; chưa đóng toàn bộ trách nhiệm hàng |
| AC-05 | K1 và K2 đã giao đúng chứng từ; điểm hoàn đã nhận K3; tiền K1 và K2 đã nộp đủ có xác nhận | Chạy đối chiếu kết thúc | Khớp 2 kiện đã giao, 1 kiện đã nhận hoàn, 1.050.000 đồng thực thu/đã nộp; không còn nghĩa vụ thu tương lai cho K3 |

**Vì sao chọn thiết kế này?**

1. **Tách phạm vi theo kiện:** K2 còn khả năng giao, K3 có căn cứ hoàn; áp một trạng thái duy nhất cho VD-208 sẽ làm mất một trong hai công việc. Bảng đầu ra giữ trạng thái tổng hợp hỗn hợp và kết quả chi tiết từng kiện.
2. **Tách lệnh khỏi trách nhiệm vật lý:** điều phối được quyết định luồng nhưng kho và bên nhận chặng xác nhận hàng thực. Nhờ vậy, một lệnh hoàn chưa thực hiện không che khuất hàng vẫn còn ở bưu cục.
3. **Tách nghĩa vụ COD khỏi tiền thực thu:** phần K3 bị hủy yêu cầu thu không làm thay đổi phiếu thu K1/K2. Đối soát có thể phát hiện tiền thiếu ngay cả khi luồng hàng đã kết thúc.
4. **Xét tính khả thi trước hạn dịch vụ:** mốc kiểm tra 11:00 và chuyến cuối 14:00 cho phép can thiệp trước khi hạn 17:00 không còn đạt được; mỗi mốc gắn người xử lý chứ không chỉ là thông báo.

**Ngoại lệ đầu-cuối cần giữ:** nếu trước khi xuất K2 phát hiện thiết bị còn kết quả chưa đồng bộ liên quan K2, khóa phát hành việc đối nghịch và giao điều phối xác minh; chưa kết luận kiện chưa giao chỉ từ trạng thái trung tâm. Nếu POD bổ sung chứng minh K2 đã giao hợp lệ, cập nhật phạm vi còn lại, hủy L2 chưa thực hiện theo quyền và đối soát phiếu thu tương ứng; không thu thêm 450.000 đồng. Nếu dữ liệu vẫn mâu thuẫn, tiếp tục hồ sơ xác minh có người chịu trách nhiệm và hạn xử lý, không ép về nhánh giao hoặc hoàn cho đủ báo cáo.

## 7. Ngoại lệ dữ liệu và tiêu chí nghiệm thu vận hành

### 7.1. Quét trùng không làm tăng lần giao, số hàng hoặc số tiền

Một thiết bị gửi lại kết quả L1 cho K1 hai lần vì mạng yếu. Hệ thống cần nhận diện đây là cùng một sự kiện nghiệp vụ, tham chiếu cùng kết quả giao và phiếu thu. Nếu hai sự kiện có nội dung xung đột, đưa vào đối chiếu thay vì gộp tùy tiện.

**Tiêu chí nghiệm thu:** với K1 đã giao và thu 600.000 đồng, khi nhận lại cùng kết quả L1, số lần giao hợp lệ, lượng đã giao, số tiền thực thu và phần còn lại không thay đổi. Nhật ký vẫn đủ để biết bản ghi đã được gửi lại.

### 7.2. Cập nhật sai thứ tự không được kéo lùi trách nhiệm

Giả sử bưu cục đã quét nhận K3 từ shipper lúc 18:00, sau đó hệ thống mới nhận sự kiện “đang giao L1” xảy ra lúc 15:00. Sự kiện muộn có thể bổ sung lịch sử, nhưng không tự đưa K3 từ bưu cục trở lại tay shipper.

**Tiêu chí nghiệm thu:** hàng vẫn nằm ở trách nhiệm bưu cục theo bàn giao đã xác minh; lịch sử thể hiện cả thời điểm xảy ra và thời điểm nhận. Nếu sự kiện muộn là POD mới mâu thuẫn với hàng đang giữ, hệ thống tạo ngoại lệ xác minh và khóa luồng bị ảnh hưởng, không âm thầm chọn một bên.

### 7.3. Mất kết nối không tạo quyết định đối nghịch

Thiết bị đang giữ kết quả giao chưa gửi lên mà trung tâm đã chuẩn bị lệnh hoàn cho cùng kiện. Trước khi giao việc mới, phải kiểm tra cờ chưa đồng bộ và quy tắc xác minh thay thế được phép. Lệnh được lập ở trung tâm không tự chứng minh rằng thiết bị đã nhận và ngừng giao.

**Tiêu chí nghiệm thu:** không cho một kiện có đồng thời hai công việc có hiệu lực yêu cầu giao cho người nhận và xuất hoàn. Khi có kết quả ngoại tuyến được nhận bổ sung, đối chiếu với phiên bản dữ liệu lúc ra quyết định; lệnh chưa thực thi được hủy/thay thế theo quyền, lệnh đã thực thi đi vào xử lý xung đột có người chịu trách nhiệm.

### 7.4. Chỉ dẫn mới phải đúng quyền và đúng phạm vi

Người nhận đề nghị “gửi lại mai” cho K2 không phải là quyền mở lại K3 đã được người gửi yêu cầu hoàn. Nhân viên kho quét K3 vào khu hoàn cũng không phải là một phê duyệt thương mại mới.

**Tiêu chí nghiệm thu:** khi người không có quyền giảm COD yêu cầu K2 chỉ thu 400.000 đồng, hệ thống không thay 450.000 đồng đang có hiệu lực. Ghi nhận yêu cầu chờ duyệt nếu quy trình cho phép, không xuất tuyến với hai số phải thu khác nhau.

### 7.5. Hết hạn giữ phải sinh việc xử lý, không tự biến thành hoàn tất

Mỗi kiện giữ chờ cần có: lý do, người phụ trách, điều kiện thoát, mốc nhắc, hạn cuối và nhánh xử lý khi hết hạn. Nếu hệ thống tự đề nghị hoàn, vẫn phải phân biệt đề nghị với phê duyệt và chuyển động hàng thực tế.

**Tiêu chí nghiệm thu:** tới mốc rà soát mà chưa có điều kiện giao tiếp, danh sách việc của người chịu trách nhiệm xuất hiện ngoại lệ. Không tự sinh bằng chứng xuất/nhận hoàn hoặc đóng COD. Nếu chưa có người duyệt thay đổi, trạng thái thể hiện đang chờ quyết định và thời gian quá hạn được ghi nhận.

### 7.6. Lệch COD phải hiển thị riêng với kết quả hàng

**Tiêu chí nghiệm thu:** K1 đã có POD nhưng tiền nộp thiếu 20.000 đồng thì kết quả giao hàng không bị xóa. Hồ sơ tài chính ghi khoản lệch và người xử lý; báo cáo không thể hiện “đã đối soát đủ”. Nếu cho phép K2 đi tiếp, khoản phải thu vẫn là 450.000 đồng; nếu khóa, lý do khóa và người có quyền giải phóng phải rõ.

### 7.7. Báo cáo phải nhìn được cả lượng tồn lẫn thời gian tồn

Tối thiểu cần nhìn được:

- Phần hàng giữ chờ còn trong hạn và đã quá hạn, theo lý do và người chịu trách nhiệm.
- Phần đã duyệt giao tiếp nhưng chưa có công việc/tuyến thực hiện.
- Phần đã duyệt hoàn nhưng chưa có bàn giao vật lý đầu tiên sang luồng hoàn.
- Phần đang hoàn nhưng chưa có xác nhận kết thúc trách nhiệm.
- Phần bị khóa do dữ liệu, hàng hoặc COD; tuổi của từng ngoại lệ.
- Tỷ lệ giao thành công sau quyết định giao tiếp, với mẫu số là số phần hàng được duyệt giao tiếp trong cùng nhóm theo dõi.

Không cộng lượt quét thành số kiện tồn. Khi tổng hợp theo đơn hay vận đơn, phải có trạng thái hỗn hợp và chỉ ra từng phần; một kiện hoàn không làm mất kết quả các kiện giao thành công.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Đánh dấu “hoàn toàn bộ VD-208” vì K3 bị từ chối | Lấy vận đơn làm đơn vị vật lý duy nhất; K2 mất cơ hội giao và K1 có nguy cơ bị mở lại | Sai: hoàn cả vận đơn → Đúng: quyết định K3 hoàn, K2 giao tiếp, giữ K1 đã giao; tổng hợp hiển thị trạng thái hỗn hợp |
| Tăng số lần giao khi nhận lại cùng kết quả L1 | Đếm bản ghi thay cho lần giao hợp lệ; kiện có thể bị xét hết lượt oan | Nhận diện cùng sự kiện, kiện, lần giao và phiếu thu; nhận lặp chỉ thêm dấu vết, không tăng số lượt, lượng giao hay tiền |
| Lệnh hoàn được duyệt là lập tức ghi “đã nhận hoàn” | Nhầm thẩm quyền đổi luồng với chứng từ bàn giao; không biết hàng đang do ai giữ | Tách các mốc duyệt hoàn, nhận về, xuất hoàn, nhận tại điểm hoàn; mỗi mốc trách nhiệm phải có bằng chứng đúng hai đầu theo quy trình |
| Bản cập nhật “đang giao” đến sau kéo kiện đã nhập bưu cục về tay shipper | Lấy thời điểm nhận dữ liệu làm thứ tự sự việc; phát sinh công việc giao đối nghịch | So thời điểm xảy ra với chuỗi bàn giao đã xác minh; bổ sung lịch sử, không tự lùi trách nhiệm; khóa xác minh nếu có POD mâu thuẫn |
| Chuyển tiền nộp thiếu 20.000 đồng của K1 sang số phải thu K2 | Trộn nghĩa vụ thu với tiền đang phải bàn giao; người nhận bị thu sai và khoản lệch bị che | Giữ K2 thu 450.000 đồng; lập khoản lệch 20.000 đồng của bảng kê L1, giao đối soát xử lý và áp dụng quy tắc khóa đúng phạm vi |
| Giữ K2 “sẽ giao hôm nay” sau khi đã lỡ chuyến cuối, hoặc tự cho hoàn vì hết giờ | Không tách khả thi tuyến, hạn dịch vụ và quyền hoàn; hàng tồn không có người quyết | Tới mốc mất khả thi, tạo việc xét lại cho điều phối; chỉ giao tiếp nếu có gia hạn và kế hoạch hợp lệ, nếu không đề nghị hoặc duyệt hoàn theo quyền; chưa có quyết định thì nêu rõ đang chờ |

## Bài thực hành

Năm bài sau là **năm nhánh độc lập**, dùng đầu vào cuối D1 ở mục 6.1 và phân bổ COD ở mục 5.2; không kế thừa kết quả của bài trước hay diễn biến chuẩn bổ sung tại mục 6.4. Mỗi kiện giao nguyên vẹn, tối đa hai lần giao hợp lệ; K2 đã dùng L1, còn hạn D2 17:00 và chuyến cuối D2 14:00. Chỉ thay dữ kiện nêu trong từng bài.

1. **Cơ bản — nhánh A:** D2 10:00 người nhận xác nhận nhận K2 đúng lịch. K3 đã được duyệt hoàn nhưng chưa xuất khỏi bưu cục. Lập bảng ba dòng K1/K2/K3, nêu quyết định, công việc tiếp theo và số COD đưa vào L2; phân biệt K3 đang chuẩn bị hoàn với đã nhận hoàn.
2. **Sự kiện lặp — nhánh D:** trước khi K2 xuất giao, hệ thống nhận lại đúng kết quả L1 của K1 cùng phiếu thu 600.000 đồng, không có nội dung thay đổi. Nêu số kiện đã giao/còn xử lý, số lần giao K1, tiền thực thu L1 và COD K2 sau nhận lặp; viết một tiêu chí nghiệm thu kiểm chứng không đếm đôi.
3. **Lệch vị trí — nhánh B:** D2 11:00 không tìm thấy K2 ở vị trí lưu kho; quét cuối và biên nhận cho thấy bưu cục đã nhận K2 cuối D1. Có được đánh dấu hoàn K2 để giải phóng danh sách chờ giao không? Lập phương án gồm phạm vi khóa, việc của bưu cục, việc của điều phối và bằng chứng cần trước khi mở lại xuất giao.
4. **Lệch tiền — nhánh C:** thay dữ kiện tiền nộp đủ bằng bảng kê L1 chỉ xác nhận nộp 580.000 đồng, còn POD và phiếu thu K1 xác nhận 600.000 đồng. Tính khoản lệch; lập bảng COD ba kiện, số phải thu L2, khoản cần đối soát. Nêu cách đặc tả phạm vi khóa khi chính sách chưa quy định có cho K2 đi tiếp hay không.
5. **Thiết kế xét lại — nhánh E:** K2 chưa ra tuyến sau mốc 14:00 D2; điều phối xác nhận không còn phương án đến trước 17:00. Không có gia hạn, chưa có phê duyệt hoàn riêng cho K2, và hợp đồng tình huống yêu cầu người có quyền duyệt hoàn đối với ca lỡ chuyến này. Viết một bản ghi xét lại gồm kết quả tạm thời, người xử lý, hành động ngay, căn cứ để được giao tiếp hoặc chuyển hoàn và một tiêu chí nghiệm thu ngăn khép hàng giả. K1 và K3 vẫn giữ dữ kiện cuối D1.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Nhánh A:** K1 giữ đã giao và tiền đã đối soát, không có việc mới. K2 tiếp tục L2 theo lịch, phải thu 450.000 đồng vì đó là phân bổ riêng của K2; điều phối kiểm tra sẵn sàng trước chuyến cuối. K3 tiếp tục chuẩn bị bàn giao hoàn theo lệnh, thu tương lai bằng 0 khi quyết định hủy nghĩa vụ thu có hiệu lực, nhưng phân bổ gốc 550.000 đồng vẫn được lưu. Chưa có bằng chứng điểm hoàn nhận nên chưa ghi đã nhận hoàn. Hai kiện còn xử lý thuộc hai luồng riêng.
2. **Nhánh D:** giữ 1 kiện đã giao là K1 và 2 kiện còn xử lý là K2/K3; K1 vẫn có một lần giao hợp lệ L1, thực thu L1 vẫn 600.000 đồng và K2 vẫn phải thu 450.000 đồng. Given kết quả L1 đã ghi nhận; When nhận lại cùng kết quả và phiếu thu; Then các đại lượng trên giữ nguyên, không sinh lượt giao hoặc khoản tiền mới, có dấu vết nhận lặp. Lý do là gửi lại dữ liệu không phải giao hoặc thu tiền thêm.
3. **Nhánh B:** không đánh dấu hoàn. Khóa xuất/điều chuyển K2 đang nghi vấn, không mở lại K1 hay chặn K3 nếu không có bằng chứng liên quan. Bưu cục kiểm đếm, truy vị trí, đối chiếu quét và bàn giao; điều phối theo dõi hạn, khả năng kịp chuyến và kích hoạt xét lại khi không còn khả thi. Chỉ mở xuất K2 khi xác nhận được đúng kiện, tình trạng, người giữ và quyết định còn hợp lệ; nếu không tìm thấy phải tiếp tục hồ sơ thiếu hàng. Không có hàng/bằng chứng thì không tạo quét hoàn hoặc tự chuyển trách nhiệm sang shipper.
4. **Nhánh C:** lệch bàn giao tiền = 600.000 − 580.000 = **20.000 đồng**. Giữ phân bổ gốc K1/K2/K3 lần lượt 600.000/450.000/550.000 đồng; L2 của K2 chỉ thu **450.000 đồng**, không phải 470.000 đồng. K3 bị hủy yêu cầu thu theo lệnh hoàn, không làm biến mất khoản lệch L1. Đối soát nhận việc 20.000 đồng với bảng kê, phiếu thu, người nộp/nhận và hạn xác minh. Vì đề chưa quy định quyền tách luồng, BA ghi rõ điểm chưa chốt và yêu cầu người có quyền quyết định phạm vi khóa hoặc cho tách luồng, cùng hạn phản hồi trước khi phát hành việc K2. Chưa đủ căn cứ để tự khẳng định được giao hoặc cấm giao vô thời hạn; BA không tự tạo quyền khóa toàn vận đơn. Kết quả POD K1 không bị xóa bởi thiếu tiền nộp.
5. **Nhánh E:** không giữ lời hứa “sẽ giao hôm nay”. Bản ghi xét lại chỉ tác động K2: chờ quyết định có hạn, điều phối dừng công việc giao chưa thực hiện, lưu việc lỡ chuyến và xác nhận không còn lịch khả thi. Chuyển ngay người có quyền để xử lý trước hạn 17:00 D2; nếu vẫn chưa có quyết định khi hết hạn, ghi ngoại lệ quá hạn và chuyển cấp theo quy trình, không tự gia hạn. Muốn giao tiếp phải có gia hạn hợp lệ cùng kế hoạch mới; muốn chuyển hoàn phải được duyệt đúng ca này và xác nhận đường hoàn. Given chưa có bàn giao sang luồng hoàn; When hết 17:00 mà chưa được duyệt; Then không tạo quét xuất/nhận hoàn hoặc ghi đã hoàn, vẫn có người chịu trách nhiệm xử lý. Điều kiện không khả thi là căn cứ xét lại, không tự tạo thẩm quyền mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một vận đơn “giao một phần” chưa đủ thông tin để phát hành một việc giao lại?
2. Giữ chờ có hạn khác khóa để xác minh ở căn cứ quyết định như thế nào?
3. Khi hàng đã giao rồi nhưng người nhận muốn trả, có được đưa lại vào “phần còn lại chưa giao” không? Vì sao?
4. Vì sao thời điểm nhận sự kiện không thể luôn quyết định ai đang chịu trách nhiệm giữ hàng?
5. Người nhận yêu cầu giảm COD nhưng không có quyền thay đổi số phải thu. Cần phân biệt những quyền nào trước khi xuất tuyến?
6. Có thể đóng hồ sơ vận đơn ngay khi tất cả kiện đã tới người nhận hoặc điểm hoàn, trong khi tiền đã thu chưa nộp đủ không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Cần biết đúng kiện/phần nào chưa giao, ai giữ, số lượt/hạn còn lại, quyền giao độc lập và COD. Trạng thái tổng hợp có thể chứa cả kiện đã giao, kiện chờ giao và kiện đang hoàn; phát hành theo vận đơn sẽ tạo việc sai phạm vi.
2. Giữ chờ là còn đủ căn cứ để tiếp tục hướng giao nhưng chờ một điều kiện cụ thể trong hạn; khóa xác minh là bằng chứng về hàng, tiền hoặc kết quả chưa đáng tin để quyết định an toàn. Cả hai cần người xử lý và hạn, nhưng điều kiện mở khóa phải giải quyết mâu thuẫn chứ không chỉ chờ lịch hẹn.
3. Không. Bàn giao hợp lệ đã khép luồng giao của phần đó; trả hàng sau giao cần quy trình thu hồi/đổi trả được duyệt riêng. Sửa ngược làm mất POD, trách nhiệm và có thể dẫn tới thu COD lại.
4. Thiết bị có thể gửi chậm một sự kiện xảy ra trước bàn giao đã xác minh. Phải đối chiếu thời điểm xảy ra, chuỗi bàn giao và phạm vi kiện; nếu bằng chứng mới thật sự xung đột thì xác minh, không chọn bản đến cuối một cách máy móc.
5. Quyền đề nghị đổi lịch/giảm tiền, quyền duyệt thay đổi thương mại và quyền lập việc vận hành là khác nhau. Chỉ dẫn phải có nguồn, phạm vi, hiệu lực và người có quyền; khi chưa duyệt, không đổi số phải thu hoặc xuất tuyến với hai số tiền có hiệu lực khác nhau.
6. Có thể đánh dấu luồng hàng đã khép nếu chứng từ đủ, nhưng không ghi đối soát hoàn tất hoặc đóng toàn bộ hồ sơ như không còn nghĩa vụ. Tiền thu chưa nộp đủ phải có khoản lệch, người xử lý và theo dõi riêng; quy tắc đóng tổng thể phải bảo toàn nghĩa vụ này.

</details>

## Checklist nghiệm thu

- [ ] Phần còn lại có danh sách mã kiện/phần tách, số lượng và ràng buộc giao độc lập; không chứa phần đã có POD hợp lệ.
- [ ] Mỗi quyết định liên kết bằng chứng nguồn, phiên bản chính sách, phạm vi quyền, người duyệt và phiên bản dữ liệu lúc duyệt.
- [ ] Kế hoạch giao tiếp kiểm tra hạn dịch vụ, số lần giao hợp lệ, lịch hẹn và chuyến cuối thực tế trước khi phát hành.
- [ ] Mỗi phần giữ chờ/khóa có lý do, người phụ trách, điều kiện thoát, mốc xét lại và nhánh khi quá hạn.
- [ ] Một kiện không có đồng thời việc giao và việc xuất hoàn có hiệu lực; cập nhật cạnh tranh bị từ chối hoặc buộc xét lại.
- [ ] Nhận lại cùng sự kiện không tăng lượt giao, lượng giao, thực thu hoặc số việc; nội dung xung đột đi vào xác minh.
- [ ] Sự kiện muộn và thiết bị chưa đồng bộ được kiểm tra trước khi đổi luồng; không kéo lùi trách nhiệm chỉ theo thứ tự nhận tin.
- [ ] Duyệt hoàn, nhận về bưu cục, xuất hoàn và nhận tại điểm hoàn được phân biệt, từng bàn giao có căn cứ hàng thực.
- [ ] COD lượt mới chỉ gồm phần được giao, giữ lịch sử phân bổ/điều chỉnh; phần hoàn không được ghi thành tiền thực thu.
- [ ] Số phải thu, thực thu và tiền nộp xác nhận được đối chiếu riêng; khoản lệch có người xử lý và quy tắc khóa đúng phạm vi.
- [ ] Báo cáo vận đơn thể hiện kết quả hỗn hợp, tuổi tồn/chờ/khóa và không đóng nghĩa vụ tiền chỉ vì hàng đã khép.

## Kết luận

Quyết định tốt không phải là “cố giao thêm một lần” hay “hoàn cho nhanh”. Đó là quyết định có phạm vi đến từng phần hàng, căn cứ từ bằng chứng, người có quyền và hạn thực hiện rõ ràng. Giữ riêng luồng hàng, kết quả giao và nghĩa vụ COD giúp doanh nghiệp vừa giao tiếp đúng phần còn khả thi, vừa hoàn đúng phần phải dừng, mà không thất lạc hàng, thu trùng tiền hoặc làm mất trách nhiệm qua các lần bàn giao.

## Tài liệu tham khảo

1. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): Tra cấu trúc sự kiện truy xuất, thời điểm sự kiện/thời điểm ghi nhận, địa điểm và thông tin nghiệp vụ để thiết kế bằng chứng quyết định và bàn giao phần hàng còn lại.
2. [GS1 — Core Business Vocabulary (CBV)](https://ref.gs1.org/standards/cbv/): Tra từ vựng bước nghiệp vụ, tình trạng và nguồn/đích trong trao đổi sự kiện; dùng thống nhất ý nghĩa giao, nhận, hoàn thay vì suy từ nhãn trạng thái nội bộ.
3. [UPU — Universal Postal Convention và Convention Regulations](https://www.upu.int): Tra bộ văn kiện Acts of the Union, các quy định về bưu gửi không phát được, chỉ dẫn người gửi và chuyển trả; dùng đối chiếu luồng giữ/chuyển hoàn trong phạm vi dịch vụ bưu chính áp dụng.

Các chuẩn sự kiện hỗ trợ mô tả bằng chứng, không tự quy định số lượt giao, hạn giữ, quyền giảm COD hay quyền hoàn. Văn kiện UPU có phạm vi áp dụng riêng; với dịch vụ logistics khác, BA phải chốt các điều kiện này từ hợp đồng, chính sách và quy định thực tế, không lấy tình huống học tập làm mặc định.
