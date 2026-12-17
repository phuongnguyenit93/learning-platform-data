# Xử lý hai thiết bị cùng cập nhật một kiện trong thời gian mất mạng

> **Trọng tâm bài học:** Phân loại các cập nhật ngoại tuyến của hai thiết bị theo đúng kiện, lần giao, bàn giao và nghĩa vụ thu hộ để khôi phục diễn biến logistics. **Nguyên tắc cốt lõi:** Giữ bằng chứng gốc nhưng chỉ công nhận tác động đủ điều kiện; không dùng thứ tự nhận bản ghi hoặc đồng hồ thiết bị để tự quyết người giữ kiện, kết quả giao và tiền COD.

## Mục tiêu học tập

- Phân biệt bản gửi lại, hai phía của một bàn giao, sự kiện khác lần giao và hai khẳng định mâu thuẫn.
- Xác định dữ liệu tối thiểu từ nhật ký quét, POD và chứng từ COD để quyết định tác động của một cập nhật.
- Thiết kế quy tắc chờ phụ thuộc, chờ đối soát và điều chỉnh mà không xóa lịch sử gốc.
- Kiểm chứng kết quả chính thức trên bốn mặt: kiện hàng, từng lần giao, chuỗi trách nhiệm và thu hộ.
- Viết tiêu chí nghiệm thu cho quét trùng, chứng từ đến muộn, bàn giao thiếu xác nhận và chênh lệch tiền thu hộ.

Khi hai thiết bị cùng làm việc ngoại tuyến, mỗi thiết bị có thể giữ một phiên bản khác nhau về người đang giữ kiện, tuyến giao và kết quả giao gần nhất. Lúc có mạng trở lại, hai bản ghi cùng gửi lên không đồng nghĩa có hai sự thật vận hành cần được ghi đè theo thứ tự nhận.

Bài học này tập trung vào cách BA logistics xác định sự kiện nào được ghi nhận vào lịch sử, sự kiện nào đủ điều kiện thay đổi trạng thái chính thức và trường hợp nào cần người vận hành đối chiếu. Phạm vi là các kiện hàng thông thường, mất kết nối ngoài ý muốn và xử lý bất đồng nghiệp vụ. Mọi mã, số tiền và thời điểm trong các ví dụ dưới đây là dữ liệu minh họa tự xây dựng, không phải quy định chung của một hãng vận chuyển.

## 1. Vì sao một kiện có thể xuất hiện trên hai thiết bị?

Một tài xế nhận tuyến trên thiết bị A. Khi thiết bị A mất mạng, điều phối chuyển một phần tuyến cho tài xế dùng thiết bị B. Hai người đã bàn giao kiện thực tế, nhưng thông tin bàn giao chưa đến hệ thống trung tâm. Thiết bị A vẫn hiện công việc cũ; thiết bị B bắt đầu ghi nhận công việc mới bằng chứng từ nhận bàn giao được phép sử dụng.

Những tình huống tương tự còn xảy ra khi:

- Nhân viên kho và tài xế cùng ghi nhận hai phía của một lần xuất kho.
- Hai ca vận hành giao nhau, thiết bị ca trước chưa gửi hết nhật ký.
- Một người đổi sang thiết bị dự phòng trong khi thiết bị cũ vẫn còn bản ghi chưa gửi.
- Một lần giao thất bại đã xảy ra trước bàn giao, nhưng thông tin ấy đến sau kết quả giao thành công của người nhận tuyến mới.

Có bốn khả năng cần phân biệt:

| Khả năng | Bản chất | Hướng xử lý nghiệp vụ |
|---|---|---|
| Hai bản ghi của cùng một thao tác | Ví dụ cùng bản xác nhận giao được gửi lại sau khi có mạng | Giữ dấu vết tiếp nhận, chỉ tính một tác động nghiệp vụ |
| Hai phía của một lần bàn giao | Một bên xác nhận giao kiện, bên kia xác nhận nhận kiện | Ghép bằng mã bàn giao, đối chiếu đủ các bên và điều kiện |
| Hai sự kiện khác nhau, cùng đúng | Giao thất bại lần 1 rồi giao thành công lần 2 | Giữ cả hai theo đúng lần giao và chuỗi trách nhiệm |
| Hai khẳng định không thể cùng có hiệu lực | Hai người đều nhận mình là người giao cùng một lần hoặc người không còn giữ kiện vẫn báo hoàn | Tạm giữ phần có tranh chấp, đối chiếu chứng cứ và ra quyết định có truy vết |

Mục tiêu không phải ép hai thiết bị hiện cùng một trạng thái ngay lập tức. Mục tiêu là không làm sai vị trí kiện, kết quả giao, người chịu trách nhiệm và tiền phải đối soát.

## 2. Xác định đúng đối tượng trước khi xử lý xung đột

Một mã quét thường giúp tìm kiện, nhưng không đủ để hiểu toàn bộ nghiệp vụ.

| Đối tượng | Câu hỏi nó trả lời | Điểm cần phân biệt |
|---|---|---|
| Đơn hàng | Khách mua hoặc yêu cầu giao những gì? | Một đơn có thể có nhiều kiện; giao xong một kiện chưa chắc hoàn tất đơn |
| Kiện hàng | Đơn vị vật lý nào đang được giữ, chuyển hoặc giao? | Đây là đối tượng của quét mã và bàn giao vật lý trong bài |
| Vận đơn | Việc chuyên chở được theo dõi bằng chứng từ/mã nào? | Quan hệ vận đơn với kiện phải theo mô hình của doanh nghiệp, không mặc định luôn một-một |
| Lần giao | Lần nào mang kiện đi giao, cho ai thực hiện, kết quả ra sao? | Một kiện có thể có nhiều lần giao; thất bại lần trước không phủ định thành công lần sau |
| Lần bàn giao | Trách nhiệm giữ kiện chuyển từ ai sang ai? | Có thể nối hai lần giao hoặc nối kho với tuyến giao |
| Giao dịch thu hộ | Khoản thu nào gắn với nghĩa vụ COD nào? | Không đồng nhất tiền đã thu ở khách với tiền đã nộp về đơn vị vận chuyển |

Ví dụ một đơn `DH-240` có hai kiện `K-240-1` và `K-240-2`. Bài này chỉ xử lý `K-240-1`. Dù kiện này giao xong, hệ thống không tự kết luận đơn `DH-240` hoàn tất nếu chưa kiểm tra kiện còn lại và quy tắc giao một phần của đơn.

BA cũng phải tách ba trục trạng thái của cùng một kiện:

1. **Trách nhiệm giữ kiện:** kho, tài xế A, tài xế B, người nhận hoặc đang chờ xác minh.
2. **Tiến độ giao nhận:** đang giao, giao thất bại, đã giao, đang hoàn hoặc trạng thái khác được doanh nghiệp định nghĩa.
3. **Thu hộ:** số tiền phải thu, số tiền được báo đã thu, số tiền đã xác nhận thu, số tiền đã nộp và phần đang chờ đối soát.

Một bản báo giao thành công đang chờ chứng minh quyền giao không được làm cả ba trục trở thành “đã hoàn tất”. Đồng thời, khoản tiền tài xế khai đã cầm phải được nhìn thấy là khoản chờ xác minh, không bị biến mất vì trạng thái giao chưa được chấp nhận.

## 3. Bằng chứng và dữ liệu cần giữ cho mỗi cập nhật

Hai dòng có cùng mã kiện và cùng trạng thái chưa đủ để kết luận chúng trùng nhau. Ngược lại, hai dòng có thời gian khác nhau vẫn có thể xuất phát từ cùng một thao tác được gửi lại.

BA cần thống nhất bộ dữ liệu tối thiểu với kho, điều phối, giao nhận và đối soát. Bảng dưới mô tả ý nghĩa nghiệp vụ, không áp đặt một thiết kế cơ sở dữ liệu.

| Nhóm dữ liệu | Thông tin cần có | Dùng để quyết định điều gì? |
|---|---|---|
| Định danh hàng | Mã kiện, mã vận đơn liên quan, đơn hàng liên quan khi cần | Có đang xử lý đúng đơn vị vật lý không? |
| Định danh công việc | Mã lần giao, mã tuyến hoặc nhiệm vụ | Hai cập nhật thuộc cùng hay khác lần thực hiện? |
| Nguồn ghi nhận | Người thao tác, thiết bị, đơn vị/ca làm việc | Ai đưa ra khẳng định, trên thiết bị nào? |
| Định danh thao tác | Mã sự kiện ổn định khi gửi lại; liên kết tới thao tác hoặc chứng từ gốc | Đây là bản gửi lại hay một nghiệp vụ khác? |
| Nội dung gốc | Loại sự kiện, kết quả, lý do, đối tượng nhận bàn giao | Thực tế mà người thao tác đã khai là gì? |
| Bối cảnh thiết bị | Công việc và người giữ kiện mà thiết bị biết lúc ghi nhận | Vì sao hai thiết bị nhìn thấy hai bối cảnh khác nhau? |
| Mốc thời gian | Giờ thiết bị ghi nhận, giờ hệ thống tiếp nhận, thời gian trên chứng từ nếu có | Có độ trễ hoặc dấu hiệu lệch giờ cần kiểm tra không? |
| Quan hệ trước/sau | Tham chiếu lần bàn giao, lần giao, bản xác nhận trước đó | Có đủ điều kiện nghiệp vụ để sự kiện có hiệu lực chưa? |
| Nhật ký quét | Mã đã quét, loại thao tác, nơi/điểm khai nhận theo quy trình | Quét để nhận kiện, xuất kiện hay xác nhận một bước giao? |
| Bằng chứng giao hàng | Chứng từ POD, người nhận, kết quả nhận, số lượng/phạm vi giao | Việc giao nào đã được chứng minh? |
| Thu hộ | Nghĩa vụ COD, số tiền, đơn vị tiền, phương thức, biên nhận | Đang xác nhận khoản thu nào, có bị tính hai lần không? |
| Quyết định xử lý | Được nhận, chờ bổ sung, trùng, không chấp nhận hoặc đã điều chỉnh | Vì sao trạng thái chính thức thay đổi hoặc giữ nguyên? |

POD là bằng chứng giao hàng. Một ảnh hoặc chữ ký chỉ có giá trị theo điều kiện doanh nghiệp quy định: phải gắn đúng kiện, đúng lần giao, đúng người nhận hoặc người nhận thay được phép và đúng phạm vi giao. Chỉ có một tệp ảnh không đủ để tự động thắng mọi chứng cứ khác.

### Đừng biến thời gian thiết bị thành “trọng tài”

Cần lưu cả thời điểm được khai đã xảy ra và thời điểm nhận được bản ghi. Hai thời điểm phục vụ các câu hỏi khác nhau:

- Thời điểm ghi nhận giúp dựng lại diễn biến được báo cáo.
- Thời điểm tiếp nhận giúp biết hệ thống đã biết thông tin từ lúc nào và đo thời gian chờ xử lý.
- Chứng từ bàn giao, mã lần giao và xác nhận của các bên giúp xác lập quan hệ nghiệp vụ.

Đồng hồ của hai thiết bị có thể lệch. Số thứ tự nội bộ của thiết bị A cũng không dùng để xếp trước/sau các sự kiện trên thiết bị B. Nếu không đủ chứng cứ về thứ tự thực tế, ghi rõ “chưa xác định được”, thay vì suy ra chắc chắn từ phút giây trên màn hình.

## 4. Quy tắc cốt lõi: giữ lịch sử, chỉ công nhận tác động đủ điều kiện

### 4.1. Tiếp nhận bản ghi khác với chấp nhận kết quả

Nên diễn đạt rõ ít nhất hai lớp:

- **Lớp bằng chứng:** đã nhận được lời khai, nhật ký quét, POD hoặc bảng kê thu hộ từ nguồn nào. Bản gốc được giữ để truy vết theo chính sách lưu trữ và phân quyền.
- **Lớp quyết định nghiệp vụ:** bản ghi nào được phép ảnh hưởng đến trạng thái, trách nhiệm giữ kiện và nghĩa vụ tiền.

Ví dụ “đã nhận báo giao của B” không được hiển thị cho khách thành “giao thành công” nếu báo giao ấy còn chờ xác minh bàn giao từ A sang B.

Các kết quả xử lý có thể được mô tả như sau:

| Kết quả | Ý nghĩa | Tác động |
|---|---|---|
| Chấp nhận | Đúng đối tượng, đủ điều kiện và không còn bất đồng cản trở | Cập nhật phần trạng thái/trách nhiệm/tiền tương ứng |
| Chờ phụ thuộc | Thiếu sự kiện hoặc chứng từ cần có trước | Chưa xác nhận kết quả cuối, nêu rõ đang thiếu gì |
| Chờ đối soát | Có chứng cứ mâu thuẫn cần xác minh | Giữ phần đang tranh chấp, chuyển đúng người xử lý |
| Trùng nghiệp vụ | Một tác động đã được công nhận từ cùng thao tác gốc | Không tăng số lần giao, số kiện hay số tiền |
| Không chấp nhận tác động | Sai kiện, sai lần, thiếu quyền thực hiện đã được xác minh hoặc nội dung không hợp lệ | Giữ bản gốc và lý do, không áp dụng tác động được đề nghị |
| Đã điều chỉnh | Có quyết định sửa kết quả từng được chấp nhận | Liên kết bản gốc với quyết định mới và xử lý tác động liên quan |

“Chờ” không phải “không chấp nhận”. Một bằng chứng bàn giao đến sau có thể giải quyết trạng thái chờ mà không yêu cầu tài xế tạo lại một sự kiện giao hàng mới.

### 4.2. Các điều kiện không được phá vỡ

BA có thể dùng các ràng buộc sau làm nền cho quy tắc nghiệp vụ:

1. Một kiện chỉ có một bên chịu trách nhiệm giữ kiện chính thức tại một thời điểm có hiệu lực. Nếu chưa xác định được, thể hiện tranh chấp cùng bên được xác nhận gần nhất; không tự tạo hai chủ giữ kiện.
2. Một lần giao chỉ có một kết quả cuối đang có hiệu lực. Các bản khai mâu thuẫn vẫn nằm trong lịch sử.
3. Người thực hiện phải có căn cứ nhận công việc và nhận kiện phù hợp tại thời điểm thực hiện. Quyền đăng nhập ứng dụng không tự chứng minh quyền giao một kiện cụ thể.
4. Một thao tác gửi lại không tạo thêm một tác động thu hộ, một lần giao hay một lần bàn giao.
5. Giao xong một kiện không tự xác nhận giao xong tất cả kiện của đơn.
6. Mọi điều chỉnh sau khi đã xác nhận phải có lý do, người quyết định và liên kết với bằng chứng gốc.
7. Sự kiện đến muộn không được tự làm lùi trạng thái hiện tại nếu nó chỉ bổ sung lịch sử cho một lần giao trước.

Đây là ràng buộc về kết quả nghiệp vụ. Chúng không hàm ý một thiết bị đang ngoại tuyến có thể biết ngay mọi thao tác của thiết bị còn lại.

### 4.3. Chọn quy tắc theo loại bất đồng

| Hai thiết bị gửi gì? | Kiểm tra trọng tâm | Quyết định phù hợp |
|---|---|---|
| Cùng một báo giao, cùng mã thao tác | Nội dung có đúng bản đã nhận không? | Một tác động, nhiều lần tiếp nhận nếu cần lưu |
| Cùng mã thao tác nhưng khác số tiền/kết quả | Đâu là bản gốc và có điều chỉnh được duyệt không? | Chờ đối soát, không coi là bản gửi lại bình thường |
| Hai thao tác khác mã nhưng cùng dẫn một biên nhận | Có cùng nghiệp vụ thu/giao hay hai nghiệp vụ thật? | Xác minh liên kết chứng từ trước khi loại trùng |
| Thất bại lần 1 và thành công lần 2 | Lần giao, bàn giao và chứng cứ có nối được không? | Giữ thất bại trong lịch sử; trạng thái hiện tại theo lần 2 |
| Hai người khai giao thành công cùng lần giao | Ai giữ kiện, ai được giao việc, POD nào phù hợp? | Chờ đối soát, không chọn theo bản đến trước hoặc nhiều ảnh hơn |
| Người giao và người nhận cùng xác nhận bàn giao | Có đúng một mã bàn giao và đủ điều kiện không? | Công nhận một lần chuyển trách nhiệm |
| “Đã hoàn về kho” và “đã giao khách” cho cùng đoạn vận hành | Kiện đang ở đâu, chứng từ nhận thực tế thuộc ai? | Giữ kết quả cuối chờ xác minh; không tự kết thúc cả hai |

Không có quy tắc “ưu tiên thiết bị mới nhất” phù hợp cho mọi hàng hóa và công đoạn. Nguồn có quyền quyết định phải được xác định theo **vai trò, công việc, chứng từ và thời điểm hiệu lực**, không theo nhãn thiết bị A hay B.

## 5. Sản phẩm mẫu: kết quả cũ đến sau kết quả mới

### Dữ kiện và chính sách minh họa

- Đơn `DH-240` có hai kiện. Chỉ xét kiện `K-240-1`, thuộc vận đơn `VD-240`; kiện còn lại không nằm trong diễn biến dưới đây.
- COD được phân bổ và phê duyệt riêng cho `K-240-1` là **600.000 VND**, thu đủ khi giao kiện; ví dụ này không cho phép giao một phần bên trong kiện.
- Tài xế An dùng thiết bị A, thực hiện lần giao `LG-01` và đã được xác nhận nhận kiện.
- Khi cần đổi tuyến, bàn giao `BG-18` từ An sang Bình phải có đủ xác nhận của hai bên và căn cứ điều phối hợp lệ. Trong ví dụ, chứng từ có đủ các điều kiện này, nhưng đến hệ thống sau báo giao.
- Bàn giao có hiệu lực lúc 09:10, đóng quyền tiếp tục lần `LG-01` của An và mở lần `LG-02` cho Bình. An không được tự tạo công việc mới từ dữ liệu cũ còn trên máy.

Bảng diễn biến dùng giờ trên chứng từ đã được đối chiếu cho mục đích học tập. Trong thực tế, khi giờ chưa được xác thực, BA không được tự áp dụng kết luận về thứ tự chỉ dựa vào bảng giờ thiết bị.

| Diễn biến thực tế đã được xác minh | Người/thiết bị | Dữ kiện ghi nhận | Thời điểm hệ thống nhận |
|---|---|---|---|
| 09:05: giao lần 1 không thành công vì người nhận vắng | An/A | `EV-A1`, `K-240-1`, `LG-01`, lý do thất bại; chưa thu tiền | 10:22 |
| 09:10: bàn giao kiện sang tuyến của Bình | An và Bình | `BG-18`, đủ xác nhận hai bên và căn cứ điều phối | 10:30 |
| 10:05: Bình giao đủ kiện cho người nhận hợp lệ | Bình/B | `EV-B1`, `LG-02`, POD phù hợp, biên nhận `PT-18`, thu 600.000 VND | 10:20 |
| Không có thao tác giao mới; thiết bị B gửi lại bản đã ghi | Bình/B | Vẫn `EV-B1`, cùng POD và `PT-18` | 10:24 |

### Xử lý theo những gì hệ thống biết ở từng thời điểm

**Lúc 10:20:** hệ thống nhận `EV-B1`, nhưng chưa nhận `BG-18` và chưa đủ căn cứ xác nhận Bình đã nhận kiện cho `LG-02`.

- Giữ báo giao, POD và lời khai thu 600.000 VND.
- Đánh dấu chờ phụ thuộc: cần xác minh bàn giao và công việc `LG-02`.
- Chưa công bố kết quả giao chính thức cho khách theo chính sách ví dụ.
- Hiển thị khoản Bình báo đã thu là **600.000 VND chờ xác minh**, chưa kết luận đã nộp tiền.
- Không buộc Bình báo giao lần nữa chỉ vì bản đầu còn chờ.

**Lúc 10:22:** nhận `EV-A1` thuộc `LG-01`. Đây là thông tin khác với `EV-B1`, không phải một bản sửa báo giao của Bình.

- Gắn thất bại vào lần giao `LG-01` để phục vụ dựng lại lịch sử.
- Giữ nhận biết rằng có một báo giao của `LG-02` đang chờ xác minh.
- Không dùng bản nhận muộn này để xóa POD của Bình hoặc kết luận kiện hiện tại phải quay về “giao thất bại”.
- Nếu một phần chuỗi chuyển trách nhiệm vẫn chưa đủ, trạng thái hiện tại tiếp tục thể hiện phần chưa xác minh đó.

**Lúc 10:24:** nhận lại `EV-B1` cùng nội dung. Hệ thống ghi nhận bản gửi lại nếu cần cho vận hành, nhưng không tạo POD thứ hai, không tăng COD thành 1.200.000 VND và không tăng số lần giao.

**Lúc 10:30:** `BG-18` được kiểm tra đủ điều kiện. Khi đó chuỗi trách nhiệm và công việc đã được nối:

```text
An giữ K-240-1, lần LG-01
    → 09:05: LG-01 thất bại, chưa thu tiền
    → 09:10: BG-18 chuyển trách nhiệm sang Bình, mở LG-02
    → 10:05: LG-02 giao đủ kiện, thu 600.000 VND
```

Kết quả nghiệp vụ cần đạt:

- `LG-01`: giao thất bại; giữ nguyên lý do và người khai.
- `LG-02`: giao thành công được chấp nhận, liên kết POD và `PT-18`.
- `K-240-1`: đã giao; Bình là người giao hoàn tất và là người khai, được xác nhận đã thu 600.000 VND theo chứng cứ.
- COD: một khoản thu 600.000 VND; chưa được đánh dấu đã nộp về công ty khi chưa có chứng từ nộp tiền.
- `DH-240`: chỉ cập nhật phần liên quan đến kiện này. Muốn kết luận đơn hoàn tất phải xét kiện còn lại.
- Lịch sử xử lý vẫn cho thấy 10:20 đã nhận báo giao, 10:30 mới đủ căn cứ chấp nhận. Không sửa giờ tiếp nhận để che độ trễ.

Điểm quan trọng là kết quả cuối không phụ thuộc việc thiết bị A hay B có mạng trước, miễn là cuối cùng nhận cùng bộ chứng cứ hợp lệ. Trạng thái tạm thời trong lúc chưa đủ chứng cứ có thể khác nhau, nhưng phải giải thích được và không phát sinh thêm tiền hoặc lần giao.

### Bộ quyết định và tiêu chí nghiệm thu hoàn chỉnh

Với đúng chính sách minh họa trên, BA có thể bàn giao bảng quyết định dưới đây cho điều phối và đội nghiệm thu. Các mốc là giờ hệ thống tiếp nhận, không thay thế thời điểm hiệu lực trên chứng từ đã xác minh.

| Điểm quyết định | Phân loại và bằng chứng | Tác động được công nhận | Việc còn mở |
|---|---|---|---|
| 10:20 nhận `EV-B1` | Báo giao mới, có POD và `PT-18`, thiếu căn cứ `BG-18` | Lưu lời khai giao và thu; chưa chấp nhận kết quả giao cuối | Điều phối kiểm tra `BG-18`, quyền thực hiện `LG-02`; 600.000 VND chờ xác minh |
| 10:22 nhận `EV-A1` | Sự kiện của `LG-01`, không phải sửa `EV-B1` | Bổ sung lịch sử thất bại của lần 1 khi đủ căn cứ của lần này | Không xóa hồ sơ đang chờ của lần 2; không suy vị trí kiện từ bản đến muộn |
| 10:24 nhận lại `EV-B1` | Cùng thao tác và cùng nội dung | Không thêm kết quả giao, số lần giao hay khoản thu | Giữ liên kết lần tiếp nhận nếu chính sách yêu cầu |
| 10:30 nhận `BG-18` hợp lệ | Đủ hai bên và căn cứ điều phối, nối `LG-01` với `LG-02` | Một bàn giao; chấp nhận `LG-02` đã giao và một khoản thu 600.000 VND | Bộ phận đối soát tiếp tục theo dõi nghĩa vụ nộp tiền; đơn hai kiện chưa tự hoàn tất |

**Tiêu chí Given–When–Then cho sản phẩm mẫu:**

1. **Given** đã lưu `EV-B1` nhưng chưa có `BG-18`, **When** người vận hành xem kiện, **Then** thấy kết quả được báo và lý do chờ, không thấy một kết quả giao chính thức chưa đủ căn cứ.
2. **Given** `EV-B1` đã được lưu, **When** nhận lại đúng sự kiện cùng nội dung, **Then** không phát sinh thêm nghĩa vụ COD hay lần giao; chỉ có một lời khai thu 600.000 VND gắn `PT-18` và giữ nguyên tình trạng xác minh của khoản đó.
3. **Given** `EV-A1`, `EV-B1` và chứng từ `BG-18` đều đủ điều kiện, **When** kết thúc đánh giá hồ sơ, **Then** `LG-01` thất bại, `LG-02` thành công, kiện đã giao, khoản thu xác nhận là 600.000 VND và tiền nộp vẫn chưa được xác nhận.
4. **Given** chỉ có `K-240-1` được giao, **When** tính tiến độ `DH-240`, **Then** không kết luận đơn hoàn tất khi thiếu kết quả kiện còn lại.

**Ba lựa chọn thiết kế và lý do:**

- Gắn kết quả với **mã lần giao**, không chỉ mã kiện, để thất bại cũ và thành công mới cùng tồn tại mà không phủ định nhau.
- Dùng **chứng từ bàn giao có hiệu lực** để nối trách nhiệm, thay vì chọn thiết bị gửi cuối; cách này vẫn giải thích được khi hai máy lệch giờ.
- Tách **thu tiền, xác nhận khoản thu và nộp tiền** để vừa không mất lời khai 600.000 VND lúc còn chờ, vừa không đóng đối soát sớm.

**Nhánh ngoại lệ:** Nếu `BG-18` chỉ có xác nhận của An, mốc 10:30 không đủ để chấp nhận chuỗi bàn giao. Hồ sơ giữ trạng thái chờ, hiện An là bên được xác nhận gần nhất kèm cảnh báo vị trí thực tế chưa xác minh; điều phối bổ sung xác nhận của Bình hoặc xử lý theo quy trình ngoại lệ được phê duyệt. Không xóa POD và không yêu cầu Bình tạo thêm một báo giao để thay chứng từ thiếu.

## 6. Khi hai cập nhật thực sự không thể cùng đúng

Tình huống trên là bất đồng có thể giải bằng việc tách hai lần giao. Không phải mọi trường hợp đều nối được như vậy.

### Trường hợp A: cùng một lần giao có hai người nhận khác nhau

Giả sử hai thiết bị đều khai `LG-02` đã giao kiện, nhưng một POD ghi người nhận là Hòa, POD còn lại ghi người nhận là Mai; chưa có căn cứ xác định ai được nhận thay. Không tự chọn chữ ký đến trước hoặc bản có thời gian muộn hơn.

Việc BA cần đặc tả:

1. Giữ cả hai khẳng định và liên kết vào cùng hồ sơ bất đồng.
2. Xác định phần đang bị chặn: kết quả giao cuối, người giao hoàn tất và khoản thu liên quan.
3. Chuyển người có trách nhiệm đối chiếu công việc, bàn giao, POD và chứng từ thu.
4. Cho phép quyết định: công nhận một bản; xác định hai bản mô tả cùng một giao thực tế; hoặc chưa đủ căn cứ và tiếp tục xác minh.
5. Ghi người ra quyết định, lý do và tác động cần điều chỉnh. Không tự xóa bản còn lại.

Nếu một kết quả đã được công bố trước khi có chứng cứ mâu thuẫn, phải đi vào quy trình xem xét lại và điều chỉnh. Không tự khẳng định kết quả cũ vẫn đúng chỉ vì nó đã được chấp nhận trước đó.

### Trường hợp B: người không còn giữ kiện gửi kết quả mới

Thiết bị A còn thấy `LG-01` đang mở và gửi một cập nhật sau khi An đã giao kiện cho Bình. Cần kiểm tra đây là:

- Sự kiện thực tế thuộc `LG-01` xảy ra trước bàn giao, chỉ đến muộn; hoặc
- Bản khai mới dựa trên màn hình công việc cũ, không có hoạt động giao thực tế tương ứng; hoặc
- Thông tin thời gian chưa rõ, cần xác minh thêm.

Chỉ trường hợp đầu có thể được bổ sung như lịch sử hợp lệ nếu đủ bằng chứng. Với trường hợp thứ hai đã được xác minh, không chấp nhận tác động chuyển trạng thái, nêu rõ công việc đã đóng sau bàn giao. Trường hợp thứ ba ở trạng thái chờ, không kết luận từ đồng hồ thiết bị.

### Trường hợp C: bàn giao chưa đủ xác nhận

Một phía báo đã giao kiện cho người kia, phía còn lại chưa xác nhận. Không nên tự chuyển trách nhiệm chỉ từ một dấu quét đơn lẻ nếu quy trình yêu cầu hai bên xác nhận.

Màn hình điều phối cần hiện:

- Bên giữ kiện được xác nhận gần nhất.
- Bàn giao đang chờ và phần xác nhận còn thiếu.
- Các hoạt động phát sinh sau bàn giao được khai nhưng chưa đủ điều kiện chấp nhận.
- Người hoặc nhóm chịu trách nhiệm kiểm tra vị trí kiện thực tế.

Khi chưa xác định vị trí, việc giữ tên bên chịu trách nhiệm gần nhất không có nghĩa đã chứng minh người đó vẫn đang cầm kiện. Cần hiển thị rõ khác biệt này để đội vận hành không đi tìm sai hướng.

## 7. Thu hộ và giao một phần: không ghép số liệu một cách máy móc

### 7.1. Trùng lời khai thu khác với thu tiền hai lần

Với COD 600.000 VND của ví dụ xuyên suốt:

| Dữ kiện nhận được | Cách hiểu trước khi đối soát | Kết quả cần bảo vệ |
|---|---|---|
| Cùng `EV-B1`, cùng `PT-18`, 600.000 VND được gửi lại | Cùng bản khai của một khoản thu | Chỉ một khoản thu 600.000 VND |
| Hai mã sự kiện, cùng `PT-18`, cùng nội dung | Có thể hai bản ghi của một khoản thu | Đối chiếu nghiệp vụ gốc, không cộng ngay |
| Hai biên nhận khác nhau, mỗi biên nhận 600.000 VND | Có thể khách đã bị thu hai lần hoặc một chứng từ sai | Ghi nhận hai lời khai, xác minh giao dịch thực tế; không tự bỏ một khoản chỉ để khớp COD |
| Một thiết bị báo 600.000 VND, thiết bị kia báo 550.000 VND cho cùng nghĩa vụ thu đủ | Có chênh lệch 50.000 VND | Chờ đối soát, không chọn số lớn hơn hoặc lấy trung bình |

Bảng kê COD cần giữ được quan hệ giữa nghĩa vụ phải thu, giao dịch thu được xác nhận, người đang chịu trách nhiệm tiền và lần nộp tiền. Một khoản báo đã thu nhưng chưa xác nhận vẫn phải xuất hiện trong phần chờ xử lý để tránh bỏ sót rủi ro vận hành.

Nếu đã thu thật hai lần, việc hoàn khoản thừa phải theo quyết định được phê duyệt và chứng từ hoàn tiền riêng. Xử lý dữ liệu trùng không phải bằng chứng rằng tiền thực tế chỉ được thu một lần.

### 7.2. Giao một phần phải có phạm vi được phép

Trong ví dụ xuyên suốt, giao một phần bên trong kiện không được phép. Nếu một thiết bị báo “giao thành công” còn thiết bị kia báo “khách chỉ nhận một phần”, không được tự chấp nhận một trạng thái trung gian và tự giảm COD.

Với dịch vụ có cho giao một phần, cần có thêm:

- Đơn vị được phép chia: theo kiện hay theo mặt hàng/số lượng trong kiện.
- Danh sách phần đã giao, phần chưa giao và nơi giữ phần còn lại.
- Căn cứ tính COD tương ứng, khoản đã thu và số còn phải thu.
- Phần việc nào thuộc lần giao hiện tại và phần nào cần lần giao sau hoặc quy trình hoàn.

Ví dụ hai thiết bị cùng báo đã giao **cùng một phần hàng** không được cộng đôi số lượng. Nếu hai thiết bị báo hai phần khác nhau, cũng phải kiểm tra chúng có nằm trong phân bổ được phép và có bằng chứng tương ứng hay không. Sự kiện đến từ hai thiết bị không tự chứng minh đã giao đủ toàn bộ đơn.

## 8. Quy trình vận hành khi dữ liệu trở lại sau mất mạng

BA nên mô tả một luồng xử lý mà kho, điều phối, tài xế và đối soát đều giải thích được:

```mermaid
flowchart TD
    A["Nhận và giữ bản ghi gốc từ thiết bị"] --> B["Xác định kiện, lần giao, nguồn và thao tác gốc"]
    B --> C{"Phân loại nghiệp vụ"}
    C -->|"Cùng thao tác, cùng nội dung"| D["Liên kết bản gửi lại, không thêm tác động"]
    C -->|"Thiếu chứng từ trước đó"| E["Chờ phụ thuộc, nêu rõ phần còn thiếu"]
    C -->|"Chứng cứ mâu thuẫn"| F["Mở hồ sơ đối soát, giao người phụ trách"]
    C -->|"Đủ điều kiện"| H["Công nhận tác động theo phạm vi chứng cứ"]
    E --> G["Đối chiếu bàn giao, POD, nhật ký quét và COD"]
    F --> G
    G --> I{"Đã đủ căn cứ quyết định?"}
    I -->|"Chưa"| J["Giữ trạng thái chờ và theo dõi hạn xử lý"]
    J -->|"Có bổ sung chứng cứ"| G
    I -->|"Có"| K["Ghi quyết định chấp nhận hoặc không chấp nhận, kèm lý do"]
    K --> L["Cập nhật phần liên quan và thông báo theo quyền"]
    H --> L
    D --> L
```

### Những việc cần thống nhất trước khi triển khai

**Hoạt động nào được phép ghi ngoại tuyến?** Có thể cho ghi nhật ký quét và khai nhận kết quả trong phạm vi công việc đã nhận. Một hoạt động nhạy cảm như đổi người giữ kiện có thể yêu cầu chứng từ thay thế hoặc chờ điều phối xác nhận. Không được mặc định mọi hoạt động ngoại tuyến đều được chấp nhận ngay khi có mạng.

**Đổi thiết bị có làm đổi người chịu trách nhiệm không?** Nếu cùng người dùng chuyển sang máy dự phòng, thường đây chỉ là thay nguồn ghi nhận. Nếu đổi người nhận tuyến và nhận kiện, phải có nghiệp vụ bàn giao. Hai trường hợp không dùng chung một nút “đổi thiết bị” để chuyển trách nhiệm vật lý.

**Ai xử lý bất đồng nào?** Điều phối xác minh công việc và bàn giao; kho xác minh xuất/nhập thực tế; phụ trách giao nhận đối chiếu POD; đối soát kiểm tra tiền. Người quyết định cuối cùng và mức phê duyệt phải được doanh nghiệp chỉ định, không giao mặc định cho bất kỳ người nào sửa được dữ liệu.

**Khi nào phải chuyển xử lý thủ công?** Thiếu chứng từ quá thời hạn, hai kết quả cuối trái nhau, không xác định vị trí kiện hoặc số tiền không khớp là các tín hiệu cần phân luồng. Thời hạn cụ thể phụ thuộc ca làm việc và cam kết dịch vụ. Hết thời hạn không tự biến lời khai thành đúng và không tự xóa phần đang chờ.

**Màn hình hiển thị gì khi còn chờ?** Tách kết quả chính thức khỏi kết quả được báo, kèm nguyên nhân chờ và người phụ trách. Người vận hành cần biết phải bổ sung chứng từ nào, thay vì chỉ thấy thông báo chung “đồng bộ lỗi”.

**Điều chỉnh có ảnh hưởng các bước sau không?** Nếu kết quả sai từng tạo thông báo giao xong, bảng kê COD hoặc công việc hoàn, quyết định điều chỉnh phải nêu rõ các phần đó cần được cập nhật, thu hồi hoặc đối chiếu thế nào. Không chỉ sửa nhãn trạng thái kiện rồi để số tiền và công việc tiếp theo giữ nguyên sai lệch.

## 9. Tiêu chí nghiệm thu theo tình huống nghiệp vụ

Các tiêu chí dưới đây dùng để quan sát kết quả và dấu vết xử lý; không yêu cầu người kiểm thử can thiệp vào cơ chế kết nối ngoài quy trình thử nghiệm được cho phép.

| Mã | Điều kiện và dữ kiện đầu vào | Kết quả chấp nhận |
|---|---|---|
| NT-01 | Nhận lại cùng `EV-B1`, nội dung giống nhau | Một kết quả giao, một khoản COD; truy được các lần tiếp nhận theo chính sách |
| NT-02 | Nhận POD của `LG-02` trước `BG-18` | Báo giao được lưu, chờ đúng chứng từ; chưa công nhận kết quả cuối khi thiếu điều kiện |
| NT-03 | Sau NT-02, bàn giao hợp lệ được bổ sung | Tự đánh giá lại bản đang chờ hoặc đưa vào luồng duyệt đã đặc tả; không yêu cầu tạo báo giao mới |
| NT-04 | Thất bại `LG-01` đến sau thành công `LG-02`, đủ chuỗi bàn giao | Lịch sử đủ hai lần; trạng thái hiện tại không lùi về thất bại |
| NT-05 | Hai thiết bị khai kết quả cuối trái nhau cho cùng lần giao | Có hồ sơ bất đồng, người xử lý, lý do chờ; không chọn theo giờ nhận |
| NT-06 | Đồng hồ hai thiết bị không thống nhất, thiếu chứng cứ trước/sau | Không kết luận thứ tự chỉ từ thời gian thiết bị; hiện yêu cầu xác minh |
| NT-07 | Thiết bị cũ gửi bản khai phát sinh sau khi quyền thực hiện đã kết thúc, đã xác minh không phải sự kiện cũ đến muộn | Không chấp nhận tác động; giữ bản gốc và lý do |
| NT-08 | Hai bên gửi hai xác nhận cho cùng `BG-18` | Một lần chuyển trách nhiệm, đủ liên kết hai bên; không tạo hai lần bàn giao |
| NT-09 | Chỉ có một xác nhận trong khi chính sách yêu cầu hai bên | Chưa công nhận bàn giao; hiện bên được xác nhận gần nhất và phần còn thiếu |
| NT-10 | Hai lời khai 600.000 và 550.000 VND cho cùng khoản phải thu đủ 600.000 VND | Hiện chênh 50.000 VND, không tự chọn một số; không đóng đối soát khi chưa có quyết định |
| NT-11 | Hai giao dịch thu khác chứng từ cùng được báo cho một nghĩa vụ COD | Không cộng vào doanh thu/tiền phải trả một cách mù quáng và không xóa lời khai thứ hai; kiểm tra thu thực tế và xử lý khoản thừa nếu có |
| NT-12 | Một kiện của đơn hai kiện đã giao đủ | Kiện đó được hoàn tất theo chứng cứ; đơn chỉ hoàn tất khi đủ điều kiện cho cả đơn |
| NT-13 | Dịch vụ không cho phép giao một phần, hai thiết bị báo phạm vi nhận khác nhau | Chờ xác minh; không tự xác nhận giao đủ hoặc giảm COD |
| NT-14 | Kết quả đã chấp nhận sau đó có quyết định điều chỉnh | Truy được bản gốc, người duyệt, lý do; trạng thái, công việc tiếp theo và tiền liên quan được đối chiếu lại |
| NT-15 | Cùng bộ chứng cứ hợp lệ đến theo các thứ tự khác nhau | Khi giải quyết xong phụ thuộc, kết quả chính thức như nhau; chỉ khác dấu vết tiếp nhận và thời gian chờ |
| NT-16 | Hai người khác nhau cùng khai đã giao thành công, mỗi người có một POD | Không mặc định hai lần giao vật lý hoặc hai khoản thu; xác minh quyền giao, bằng chứng và giao dịch thực tế |

Với NT-15, cần so sánh cả bốn phần: trạng thái kiện, kết quả từng lần giao, chuỗi trách nhiệm giữ kiện và COD. Chỉ nhìn một nhãn “đã giao” có thể bỏ sót tiền bị tính hai lần hoặc trách nhiệm bàn giao bị gán sai.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Bản đến sau tự ghi đè kết quả đã có | Nhầm giờ nhận với thứ tự giao thực tế; kiện đã giao có thể bị lùi thành thất bại | Sai: chọn theo 14:15 muộn hơn 14:10. Đúng: đối chiếu mã lần giao, bàn giao và POD; nếu chưa đủ thì chờ xác minh |
| Mỗi lần thiết bị gửi lại đều tăng số tiền đã thu | Không gắn bản nhận với thao tác và chứng từ gốc; COD bị tính hai lần | Giữ mã sự kiện ổn định, so nội dung và biên nhận; cùng thao tác chỉ một tác động, nhưng khác nội dung phải vào đối soát |
| Chỉ dùng mã kiện để gộp mọi kết quả | Bỏ mất mã lần giao; thất bại lần cũ trở thành mâu thuẫn giả với thành công lần mới | Giữ từng kết quả theo lần giao; nối chúng bằng chuỗi bàn giao và căn cứ nhận công việc |
| Đổi thiết bị được hiểu là đổi người giữ kiện | Trộn nguồn ghi nhận với trách nhiệm vật lý; điều phối có thể quy trách nhiệm sai người | Cùng người đổi máy chỉ đổi nguồn ghi; khác người nhận kiện cần nghiệp vụ bàn giao đủ chứng từ |
| Loại hẳn lời khai thu vì báo giao chưa được chấp nhận | Đồng nhất tiền với nhãn trạng thái giao; không còn thấy khoản tiền cần theo dõi | Hiện riêng tiền được báo, tiền được xác nhận và tiền đã nộp; lời khai chưa đủ căn cứ nằm trong danh sách chờ có người xử lý |
| Giao xong một kiện thì đóng cả đơn và giảm COD tùy ý | Không kiểm tra phạm vi giao và phân bổ tiền; bỏ sót kiện còn lại hoặc làm lệch công nợ | Tính tiến độ theo từng kiện/phần được phép; giữ COD theo phân bổ đã duyệt, thay đổi phải có căn cứ và phê duyệt |

## Bài thực hành

Bốn bài độc lập dưới đây tăng dần từ nhận diện bản gửi lại đến xử lý hồ sơ mâu thuẫn. Không cộng dồn kiện, chứng từ hoặc số tiền giữa các bài.

### Bài 1. Một thao tác, hai lần tiếp nhận

Kiện `K-401`, vận đơn `VD-401`, lần giao `LG-401` có COD thu đủ **250.000 VND**. Lan đã được xác nhận nhận kiện và công việc. Hai dòng đến từ cùng thiết bị: dòng thứ nhất chứa `EV-401`, POD `P-401`, biên nhận `T-401`, giao đủ và thu 250.000 VND; dòng thứ hai gửi lại đúng mã sự kiện, nội dung và chứng từ. Mọi điều kiện của lần giao và khoản thu đều đã hợp lệ; chưa có chứng từ nộp tiền.

**Đầu ra:** Lập bốn dòng kết luận: số lần giao được tính, số khoản thu, số tiền xác nhận đã thu, tình trạng nộp tiền. Giải thích vì sao hai lần tiếp nhận không phải hai lần giao.

### Bài 2. Báo giao đến trước bàn giao chưa đủ xác nhận

Kiện `K-402` có COD bằng 0. Minh là bên giữ kiện được xác nhận gần nhất ở `LG-402-1`. Thiết bị của Vân gửi báo giao `EV-402` cho `LG-402-2`, có POD gắn đúng kiện. Đã có căn cứ điều phối chuyển công việc và bản bàn giao `BG-402` do Minh xác nhận, nhưng thiếu xác nhận của Vân. Chính sách yêu cầu đủ hai bên; giờ trên hai thiết bị chưa được kiểm chứng. Chưa có báo giao nào được chấp nhận.

**Đầu ra:** Viết ba nội dung màn hình phải hiện lúc này và một tiêu chí Given–When–Then khi xác nhận còn thiếu được bổ sung hợp lệ, không có mâu thuẫn khác. Không suy đoán ai đang cầm kiện chỉ từ giờ thiết bị.

### Bài 3. Hai kiện của một đơn, giao một phần theo kiện

Đơn `DH-403` có `K-403-A` và `K-403-B` thuộc vận đơn `VD-403`. Chính sách cho giao từng kiện nguyên vẹn, không tách hàng bên trong kiện. COD đã phân bổ và duyệt: A là **180.000 VND**, B là **320.000 VND**. Hai thiết bị của cùng người giao ghi hai mã sự kiện khác nhau nhưng cùng báo giao A, cùng POD `P-403-A` và biên nhận `T-403-A`. Đối chiếu xác nhận chỉ một lần giao thực tế và một khoản thu 180.000 VND. B vẫn tại kho đã có chứng từ; chưa có chứng từ nộp tiền.

**Đầu ra:** Lập bảng kết quả cho A, B, tiến độ đơn, tiền xác nhận đã thu, tiền còn phải thu theo phân bổ và tình trạng nộp tiền. Nêu cách liên kết hai lời khai để không mất lịch sử và không cộng đôi tiền.

### Bài 4. Tách bản gửi lại khỏi bất đồng thật

Kiện `K-315` thuộc vận đơn `VD-315`, chỉ có một lần giao `LG-315`. COD phải thu đủ là **420.000 VND**. Chính sách không cho giao một phần. Hệ thống đã xác nhận Dũng nhận kiện và thực hiện lần giao này; chưa có chứng từ chuyển quyền cho người khác.

Sau mất mạng, nhận các bản ghi sau. Giờ trong cột cuối là giờ hệ thống tiếp nhận, không phải chứng cứ về thứ tự giao thực tế.

| Bản ghi | Người và thiết bị | Nội dung | Giờ nhận |
|---|---|---|---|
| `R-1` | Dũng/thiết bị A | `EV-D1`: giao đủ `K-315`, `LG-315`; POD `P-315`; biên nhận `T-315`, 420.000 VND | 14:10 |
| `R-2` | Dũng/thiết bị A | Gửi lại đúng `EV-D1`, cùng nội dung và chứng từ | 14:12 |
| `R-3` | Hạnh/thiết bị B | `EV-H1`: giao đủ cùng kiện, cùng lần giao; POD `P-316`; biên nhận `T-316`, 400.000 VND | 14:15 |

Chưa có kết luận về giao dịch tiền thực tế của `R-3`. Việc không thấy chứng từ chuyển quyền cho Hạnh có thể là thiếu chứng từ gửi lên, nên phải kiểm tra trước khi kết luận bản khai sai.

**Đầu ra:** Trả lời đủ năm câu hỏi để tạo biên bản xử lý hồ sơ:

1. Bản ghi nào có thể xác định ngay là gửi lại? Có bao nhiêu báo giao khác nhau cần xem xét?
2. Có được đổi kết quả sang bản của Hạnh chỉ vì hệ thống nhận nó sau không?
3. Những điều gì còn thiếu để quyết định người giao, người nhận kiện hợp lệ và tiền đã thu?
4. Nếu `R-1` đã được chấp nhận trước 14:15, cần xử lý thế nào khi `R-3` đến?
5. Sau xác minh, giả sử xác nhận Dũng giao đúng và chỉ có một khoản thu thực tế 420.000 VND; Hạnh đã chọn nhầm kiện và không thu tiền cho `K-315`. Kết quả cuối cần là gì?

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Bài 1

- **Số lần giao:** một lần `LG-401` có kết quả thành công, vì không phát sinh thao tác giao mới.
- **Số khoản thu:** một khoản gắn `T-401`, vì hai dòng cùng mô tả một giao dịch.
- **Tiền xác nhận đã thu:** 250.000 VND, không phải 500.000 VND; dòng gửi lại không tạo nghĩa vụ hay dòng tiền mới.
- **Nộp tiền:** chưa xác nhận, vì chưa có chứng từ nộp dù đã xác nhận thu ở khách.

Có thể lưu hai lần tiếp nhận theo chính sách truy vết, cùng liên kết về `EV-401`, mà vẫn chỉ tính một tác động.

### Bài 2

Ba nội dung màn hình:

1. `EV-402` đã được tiếp nhận, báo giao của `LG-402-2` đang chờ xác nhận nhận bàn giao của Vân; chưa công bố giao thành công chính thức.
2. Minh là bên giữ kiện được xác nhận gần nhất; vị trí thực tế hiện tại chưa được kết luận. Dữ liệu hiện có không chứng minh Minh vẫn đang cầm kiện.
3. Điều phối là nhóm xử lý phần thiếu của `BG-402`, với hạn theo quy trình; không yêu cầu Vân tạo báo giao mới.

**Given** `EV-402` đang chờ `BG-402` và các điều kiện khác đã đủ, **When** xác nhận của Vân được bổ sung, kiểm tra hợp lệ và không còn mâu thuẫn, **Then** đánh giá lại chính `EV-402`, công nhận bàn giao một lần và kết quả `LG-402-2` theo chứng cứ; giữ đủ dấu vết đã chờ. Căn cứ là chuỗi bàn giao, không phải giờ trên hai thiết bị.

### Bài 3

| Đối tượng / khoản mục | Kết quả |
|---|---|
| `K-403-A` | Đã giao một kiện nguyên vẹn, một kết quả thực tế gắn `P-403-A` |
| `K-403-B` | Chưa giao, tại kho theo chứng từ |
| `DH-403` | Giao một phần theo kiện, chưa hoàn tất đơn |
| Tiền xác nhận đã thu | 180.000 VND, một khoản gắn `T-403-A` |
| Tiền còn phải thu theo phân bổ | 320.000 VND của B; tổng nghĩa vụ 500.000 VND trừ khoản đã thu 180.000 VND |
| Tình trạng nộp tiền | Chưa xác nhận nộp khoản đã thu, vì thiếu chứng từ nộp |

Liên kết hai mã sự kiện với cùng giao thực tế và cùng `T-403-A`, giữ cả lời khai cùng kết luận đối chiếu. Không loại trùng chỉ vì số tiền giống nhau; ở đây đã có xác minh cùng một giao dịch. Không tính thu 360.000 VND và không đóng đơn khi B chưa giao.

### Bài 4

1. `R-2` là bản gửi lại của `EV-D1`, không tạo thêm lần giao hoặc thu hộ. Có hai báo giao nghiệp vụ khác nhau cần xem xét: `EV-D1` và `EV-H1`.
2. Không. Thời điểm nhận muộn hơn không chứng minh giao thực tế đúng hơn. Số tiền 400.000 VND còn lệch 20.000 VND so với nghĩa vụ thu đủ 420.000 VND; cũng không được lấy số nhỏ hơn làm mức COD mới.
3. Cần kiểm tra có bàn giao/căn cứ điều phối cho Hạnh hay không, POD nào gắn đúng kiện và người nhận, hai biên nhận có phản ánh giao dịch thực tế hay bản khai nhầm, và ai đang giữ tiền. Không đủ căn cứ chỉ từ hai nhãn “giao đủ”.
4. Giữ dấu vết đã chấp nhận `R-1`, mở hồ sơ xem xét bất đồng và đánh dấu phần liên quan đang được xác minh theo chính sách hiển thị. Không tự ghi đè bằng `R-3`, cũng không bỏ qua `R-3` chỉ vì đã có kết quả trước đó. Nếu cần sửa kết quả cuối, phải có quyết định điều chỉnh và kiểm tra tác động COD.
5. Công nhận Dũng giao xong `K-315` trong `LG-315`; một khoản thu thực tế 420.000 VND gắn `T-315`, chưa kết luận đã nộp về công ty. `EV-H1` không có tác động với kiện này vì đã xác minh chọn nhầm; giữ bản gốc và lý do xử lý. Không cộng thành 820.000 VND, không ghi thiếu 20.000 VND và không tự sửa lời khai của Hạnh thành một khoản thu mới cho kiện khác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã tiếp nhận báo giao” không đồng nghĩa “đã chấp nhận giao thành công”?
2. Khi nào hai kết quả thất bại và thành công của cùng một kiện không phải bất đồng thật?
3. Cùng mã sự kiện nhưng số tiền khác nhau có được coi ngay là bản gửi lại bình thường không?
4. Vì sao giữ tên bên chịu trách nhiệm được xác nhận gần nhất không chứng minh vị trí thực tế của kiện?
5. Nếu chưa đủ POD và bàn giao, có được bỏ khỏi bảng kê khoản tiền tài xế khai đã thu không?
6. Khi đổi thứ tự tiếp nhận cùng một bộ chứng cứ hợp lệ, cần so sánh những kết quả nào để xác nhận nghiệp vụ nhất quán?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Tiếp nhận chỉ xác nhận đã giữ lời khai và chứng cứ; chấp nhận đòi hỏi đủ quyền thực hiện, phạm vi giao và quan hệ bàn giao. Nếu gộp hai bước, khách có thể thấy giao xong khi trách nhiệm còn chưa rõ.
2. Khi chúng thuộc hai lần giao khác nhau và có chuỗi công việc, bàn giao phù hợp. Khi ấy thất bại cũ bổ sung lịch sử, không phủ định thành công của lần sau.
3. Không. Cùng mã nhưng khác nội dung là bất đồng cần đối chiếu bản gốc và quyết định điều chỉnh; tự loại trùng có thể làm mất chênh lệch tiền.
4. Vì đó là kết luận trách nhiệm dựa trên chứng cứ đã đủ, còn bàn giao vật lý có thể đã xảy ra nhưng chưa đủ xác nhận. Màn hình phải tách hai ý để không dẫn người vận hành tìm sai chỗ.
5. Không. Phải giữ riêng khoản được báo là chờ xác minh, gắn người xử lý; thiếu bằng chứng giao chưa chứng minh tiền không tồn tại. Tuy nhiên chưa được coi khoản ấy là đã xác nhận thu hoặc đã nộp.
6. So sánh trạng thái kiện, kết quả từng lần giao, chuỗi trách nhiệm và COD sau khi xử lý hết phụ thuộc/bất đồng. Dấu vết tiếp nhận và thời gian chờ có thể khác; kết quả nghiệp vụ cuối phải như nhau với cùng chứng cứ và chính sách.

</details>

## Checklist nghiệm thu

- [ ] Mỗi báo giao xác định được kiện, vận đơn liên quan và mã lần giao; không dùng mã đơn thay cho mã kiện.
- [ ] Phân biệt được bản gửi lại cùng nội dung với cùng mã nhưng nội dung bị thay đổi.
- [ ] Hai phía của một bàn giao hợp lệ chỉ tạo một lần chuyển trách nhiệm.
- [ ] Báo giao đến trước bàn giao giữ được POD và lý do chờ, chưa tự công bố kết quả cuối.
- [ ] Bằng chứng đến muộn kích hoạt đánh giá lại hồ sơ đang chờ mà không tạo lần giao hoặc khoản thu mới.
- [ ] Thất bại của lần giao trước không làm lùi kết quả thành công hợp lệ của lần sau.
- [ ] Hai kết quả cuối mâu thuẫn có người xử lý, phần bị chặn và quyết định kèm lý do; hết hạn không tự coi là đúng.
- [ ] Tiền được báo, tiền được xác nhận thu và tiền đã nộp được tách riêng; chênh lệch có chứng từ và người đối soát.
- [ ] Giao một phần chỉ áp dụng đúng đơn vị/phân bổ đã duyệt; giao một kiện không tự đóng đơn nhiều kiện.
- [ ] Kết quả đối chiếu đủ bốn mặt nghiệp vụ vẫn giống nhau khi thay thứ tự tiếp nhận cùng bộ chứng cứ hợp lệ.
- [ ] Mỗi điều chỉnh liên kết được bản gốc, người phê duyệt, lý do và các tác động cần đối chiếu lại; quyền xem chứng cứ phù hợp vai trò.

## Kết luận

Hai thiết bị cùng cập nhật một kiện ngoại tuyến là bài toán khôi phục đúng diễn biến và trách nhiệm. BA cần buộc mỗi quyết định trở về đúng kiện, đúng lần giao, đúng bàn giao và đúng khoản tiền. Nhật ký quét, POD và bảng kê COD cung cấp chứng cứ để phân biệt bản gửi lại, sự kiện đến muộn và bất đồng thật. Giữ lịch sử gốc, tách tiếp nhận khỏi chấp nhận và chỉ cho tác động đủ điều kiện đi vào trạng thái chính thức sẽ giúp vận hành giải quyết được xung đột mà không đánh mất hàng hoặc làm sai tiền.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ cách mô tả sự kiện và truy vết. Quy tắc bàn giao hai bên, điều kiện POD, phân bổ COD và thẩm quyền phê duyệt trong bài là chính sách minh họa, không phải yêu cầu mặc định của các tiêu chuẩn này.

1. [GS1 — EPCIS](https://www.gs1.org/standards/epcis)  
   Tra cứu mô hình sự kiện truy xuất hàng hóa và phân biệt thời điểm sự kiện với thời điểm ghi nhận để mô tả nhật ký logistics.
2. [GS1 — Core Business Vocabulary](https://ref.gs1.org/standards/cbv/)  
   Tra cứu từ vựng chuẩn về bước nghiệp vụ và trạng thái kinh doanh khi thống nhất ý nghĩa của các sự kiện bàn giao, vận chuyển và giao nhận.
3. [Microsoft Learn — Event Sourcing pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/event-sourcing)  
   Tham khảo nguyên tắc lưu lịch sử sự kiện và dấu vết kiểm toán; không dùng mẫu kiến trúc này thay cho quyết định nghiệp vụ về người giữ kiện hay tiền thu hộ.
