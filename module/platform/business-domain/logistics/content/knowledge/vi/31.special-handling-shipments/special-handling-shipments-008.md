# Phát hiện vi phạm điều kiện bảo quản và quyết định dừng giao

> **Trọng tâm bài học:** Phát hiện dấu hiệu không đáp ứng điều kiện ngoại quan hoặc nhận diện đã thỏa thuận cho từng kiện, rồi nối bằng chứng đó với khóa dừng và người đang giữ hàng. **Nguyên tắc cốt lõi:** Dừng đúng phạm vi, không lấy quét vị trí, POD hay yêu cầu của người nhận làm quyền mở khóa; chỉ chấp nhận kết quả giao khi các điều kiện hiện hành và thẩm quyền đều hợp lệ.

## Mục tiêu học tập

- Phân biệt quan sát, kết luận điều kiện và quyết định dừng hoặc tiếp tục bằng bằng chứng của từng kiện.
- Xác định phạm vi ảnh hưởng lên đơn hàng, kiện hàng, vận đơn và lần giao khi chỉ một kiện bị dừng.
- Thiết kế hồ sơ giữ gồm định danh, người giữ, phiên bản chính sách, bằng chứng và quyền quyết định qua từng lần bàn giao.
- Kiểm chứng quy tắc chuyển trạng thái khi quét trùng, cập nhật sai thứ tự hoặc thiết bị mất kết nối.
- Tính riêng phần COD chưa thu do chưa giao và chênh lệch tiền đã thu so với đã nộp, rồi viết tiêu chí nghiệm thu tương ứng.

Một kiện hàng đã được quét lên chuyến chưa chắc còn đủ điều kiện để giao. Khi bằng chứng tại kho hoặc điểm giao cho thấy điều kiện đã bị vi phạm, hệ thống phải giúp người vận hành dừng đúng kiện, giữ nguyên dấu vết và chuyển quyết định cho đúng người. Nếu chỉ thêm một trạng thái “hàng lỗi”, doanh nghiệp vẫn có thể giao nhầm kiện đang bị giữ, ghi nhận thành công cho cả vận đơn hoặc thu hộ sai số tiền.

Bài học này tập trung vào phân tích nghiệp vụ logistics: xác định tín hiệu phát hiện, phạm vi dừng, bằng chứng cần có, quyền quyết định và tiêu chí nghiệm thu từ lúc tiếp nhận đơn qua kho, trung chuyển đến giao nhận. Kiến thức BA nền tảng không được trình bày lại.

> Toàn bộ hàng hóa, mã số, điều kiện và chính sách trong bài đều là giả định học tập. Hàng minh họa là tranh giấy trang trí đóng hộp, không có yếu tố nguy hại. Các điều kiện dưới đây là quy ước bảo toàn hình thức sản phẩm của một doanh nghiệp hư cấu, không phải tiêu chuẩn bảo quản thực tế hay hướng dẫn đánh giá chất lượng chuyên ngành.

## 1. Bối cảnh và ranh giới của quyết định

**Dừng giao** trong bài là khóa nghiệp vụ để chưa bàn giao kiện cho người nhận. **Giữ xử lý** là hồ sơ quản lý kiện đã bị dừng: vị trí quản lý, người chịu trách nhiệm, lý do, bằng chứng và việc cần giải quyết. Hai khái niệm này không đồng nghĩa với hủy đơn, kết luận bồi thường hay tự động trả hàng.

Một quyết định dừng có thể được lập tại tiếp nhận, xuất kho, nhận trung chuyển hoặc trước khi giao. Việc hệ thống nhận thông tin muộn không làm mất nhu cầu dừng. Tuy nhiên, hệ thống cũng không thể biến một kiện đã thực sự giao thành kiện đang còn tại kho; trường hợp đó phải mở xử lý sai lệch sau giao và giữ lịch sử thực tế.

Phạm vi bài chỉ bao gồm phát hiện, ghi bằng chứng, dừng, giữ và kiểm soát thẩm quyền. Bài không hướng dẫn khôi phục sản phẩm, thay đổi điều kiện bảo quản hay tìm cách vượt qua khóa dừng.

## 2. Chuyển điều kiện sản phẩm thành quy tắc có thể kiểm chứng

### 2.1. Bộ điều kiện giả định

Doanh nghiệp hư cấu Mộc Giấy bán tranh giấy trang trí. Mỗi kiện có hộp trưng bày bên trong và một nhãn định danh điều kiện trên lớp bao ngoài. Chính sách `MG-DECOR-v3` có hiệu lực cho các kiện được chấp nhận theo phiên bản này:

| Mã điều kiện | Nội dung giả định trong hợp đồng | Bằng chứng để kiểm tra | Khi không kết luận được |
|---|---|---|---|
| DK-01 | Tem kiểm soát trên hộp phải còn nguyên tại điểm kiểm tra được quy định | Quan sát của người được giao kiểm tra, ảnh gắn đúng mã kiện và điểm kiểm tra | Ghi “chưa xác định”, giữ để xác minh |
| DK-02 | Vùng đánh dấu trên hộp không có nếp gập làm biến dạng vùng đó | Ảnh toàn kiện và ảnh vùng đánh dấu, kết quả kiểm tra có người chịu trách nhiệm | Không dùng ảnh mờ để kết luận đạt |
| DK-03 | Mã kiện và mã hồ sơ điều kiện phải đối chiếu được | Lần quét mã, hồ sơ gán điều kiện tại tiếp nhận | Chặn giao khi chưa xác minh được đúng kiện |

Đây là các điều kiện hư cấu về ngoại quan và nhận diện của đồ trang trí. “Không có ảnh vi phạm” không phải bằng chứng điều kiện đã đạt. “Tem còn nguyên” cũng chỉ đáp ứng DK-01, không thay cho kiểm tra DK-02 và DK-03.

BA cần chốt với chủ chính sách: điểm kiểm tra bắt buộc, người kiểm tra, định nghĩa đạt/không đạt/chưa xác định, bằng chứng tối thiểu và người được xác nhận kết quả. Không để lập trình viên tự suy từ tên trường như `isGood` hay tự chọn điều kiện mặc định.

### 2.2. Phiên bản chính sách và tính liên tục của hồ sơ

Hồ sơ tiếp nhận cần lưu phiên bản điều kiện đã áp dụng, không chỉ một liên kết đến “chính sách mới nhất”. Khi thay đổi chính sách, phải xác định phạm vi hiệu lực cho lô hồ sơ liên quan. Không tự đánh giá lại lịch sử bằng phiên bản mới rồi xóa kết quả cũ.

Các câu hỏi đặc thù logistics cần được trả lời:

- Điều kiện gắn với từng mặt hàng, từng kiện hay cả vận đơn?
- Sau chia kiện hoặc thay đổi cách ghép vận đơn, mỗi kiện mới nhận hồ sơ điều kiện nào và liên hệ với kiện nguồn ra sao?
- Một lần bàn giao thiếu hồ sơ điều kiện có được ghi nhận là đã nhận giữ hàng không? Có được tiếp tục xuất chuyến không?
- Khi phát hiện dấu hiệu tại trung chuyển, điểm nào giữ hàng và ai xác nhận đã nhận trách nhiệm?

Trong mô hình của bài, việc nhận giữ hàng thực tế vẫn được ghi nhận dù chứng từ thiếu. Nhưng thiếu hồ sơ bắt buộc tạo khóa giữ xử lý, không tạo quyền tiếp tục giao. Nhờ vậy hệ thống vừa phản ánh được hàng đang ở đâu, vừa không biến thiếu chứng từ thành kết quả đạt.

## 3. Đơn hàng, kiện hàng, vận đơn và lần giao

Không dùng một trường trạng thái chung cho cả bốn đối tượng.

| Đối tượng | Ý nghĩa trong bài | Tác động khi phát hiện vi phạm |
|---|---|---|
| Đơn hàng | Cam kết thương mại, danh sách hàng và số tiền khách phải trả | Có thể còn phần chưa thực hiện; chưa mặc nhiên bị hủy |
| Kiện hàng | Đơn vị vật lý có mã quét và hồ sơ điều kiện riêng | Là phạm vi khóa dừng mặc định |
| Vận đơn | Hồ sơ vận chuyển liên kết các kiện trong phạm vi dịch vụ | Tổng hợp tình trạng từng kiện; không được ghi hoàn tất nếu còn kiện chưa có kết quả phù hợp |
| Lần giao | Một lần tổ chức tiếp cận người nhận của vận đơn, có kết quả theo từng kiện | Có thể giao được một kiện, dừng kiện khác; không lấy một chữ ký làm kết quả chung |

Ví dụ, đơn `DH-840` có hai kiện `K-840-A` và `K-840-B` trong vận đơn `VD-840`. Lần giao `LG-840-01` có hai kết quả kiện. Nếu B bị dừng trước bàn giao, điều đó không tự làm mất bằng chứng giao thành công của A, cũng không cho phép đánh dấu B thành công theo A.

Quy tắc phạm vi cần nói rõ cả chiều mở rộng. Nếu phát hiện mã hồ sơ bị gán nhầm giữa nhiều kiện và chưa xác định được kiện nào chịu ảnh hưởng, người có thẩm quyền có thể mở hồ sơ giữ với danh sách kiện cụ thể và lý do. Không mở rộng khóa bằng cách sửa trạng thái toàn tuyến mà không có căn cứ và danh sách đối tượng.

## 4. Chuỗi bằng chứng từ phát hiện đến bàn giao trách nhiệm

### 4.1. Bốn lớp dữ liệu không được trộn lẫn

1. **Quan sát:** người vận hành thấy tem rách hoặc ảnh không rõ. Đây là thông tin đầu vào, có thể chưa đủ kết luận.
2. **Bằng chứng:** ảnh, nhật ký quét, biểu mẫu kiểm tra, nguồn và thời điểm gắn với đúng kiện.
3. **Kết luận điều kiện:** đạt, vi phạm hoặc chưa xác định, kèm mã điều kiện và người xác nhận.
4. **Quyết định vận hành:** dừng, tiếp tục giữ, cho phép tiếp tục sau khi xác minh cảnh báo sai, hoặc chuyển sang quy trình xử lý khác đã được phê duyệt.

Ảnh có thể là bằng chứng nhưng không tự có thẩm quyền cho phép giao. Một bản ghi “đạt” cũ cũng không vô hiệu hóa một cảnh báo mới đang mở.

### 4.2. Dữ liệu tối thiểu của sự kiện phát hiện

| Nhóm | Dữ liệu cần có | Mục đích vận hành |
|---|---|---|
| Định danh | Mã sự kiện, mã kiện, vận đơn, đơn, lần giao nếu có | Tránh khóa nhầm đối tượng |
| Ngữ cảnh | Điểm kiểm tra, vị trí nghiệp vụ, người/thiết bị ghi nhận, người đang giữ kiện | Xác định nơi hành động và trách nhiệm hiện tại |
| Điều kiện | Mã điều kiện, phiên bản chính sách, quan sát và mức kết luận | Phân biệt nghi vấn với vi phạm đã xác nhận |
| Thời gian | Thời điểm quan sát, thời điểm máy chủ nhận, số thứ tự cục bộ nếu có | Đối chiếu sự kiện đến muộn hoặc đồng hồ thiết bị lệch |
| Bằng chứng | Mã tham chiếu ảnh/biểu mẫu, người tạo, thời điểm tạo, liên kết kiện | Cho phép kiểm tra nguồn và nội dung |
| Quyết định | Mã hồ sơ giữ, phạm vi khóa, lý do, người quyết định, quyền tại thời điểm quyết định | Kiểm tra tính hợp lệ của dừng và giải quyết |

Không bắt thiết bị có mạng mới cho phép người giao ghi nhận dấu hiệu và dừng tại chỗ. Hồ sơ cục bộ cần có định danh ổn định để đồng bộ lại, trạng thái “chưa đồng bộ” và chỉ dẫn không bàn giao khi chưa giải quyết nghi vấn. Nếu không ghi được bằng chứng tối thiểu, người vận hành vẫn dừng giao và báo đầu mối được chỉ định; thiếu ảnh là việc cần bổ sung, không phải lý do tiếp tục giao.

### 4.3. Bàn giao kiện đang bị giữ

Mỗi lần thay đổi người giữ cần một bản ghi gồm kiện, hồ sơ giữ còn mở, bên giao, bên nhận, điểm bàn giao, thời điểm thực tế, tình trạng quan sát và bằng chứng xác nhận nhận hàng. Hệ thống phải giữ liên hệ với nhật ký quét mã.

Quét “đến kho” là sự kiện vị trí. Nếu quy trình yêu cầu người nhận xác nhận trách nhiệm, lần quét đó chưa đủ để kết luận trách nhiệm đã chuyển. Bàn giao kiện bị giữ cũng không phải giải phóng khóa. Nếu bên nhận chưa xác nhận, giao diện cần hiện “chờ xác nhận bàn giao” và đầu mối chịu trách nhiệm xử lý phần chưa xác nhận, không để hai bên cùng được hiển thị là đã hết trách nhiệm.

Lịch sử giữ giúp xác định các mốc kiểm soát; tự nó chưa chứng minh được thời điểm phát sinh hư hại hay bên phải bồi thường.

## 5. Thiết kế trạng thái theo hai trục

Một trục phản ánh hành trình vật lý; trục kia phản ánh điều kiện cho phép giao.

| Trục | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Hành trình | Đã nhận giữ, tại kho, đang trung chuyển, đang đi giao, đã giao, chờ xử lý tiếp theo | Kiện đã đi đến đâu và kết quả vận chuyển thực tế |
| Kiểm soát điều kiện | Chưa kiểm tra, đủ điều kiện tại điểm kiểm tra, nghi vấn đang giữ, vi phạm đã xác nhận, cảnh báo sai đã được xác minh | Có được thực hiện bước giao tiếp theo không |

Ví dụ một kiện có thể đồng thời là “đang đi giao” và “nghi vấn đang giữ”. Không sửa thành “tại kho” chỉ để biểu diễn khóa. Ngược lại, quét nhận vào kho không làm kiện chuyển từ “vi phạm đã xác nhận” sang “đủ điều kiện”.

### 5.1. Chuyển trạng thái kiểm soát

```mermaid
flowchart TD
    A["Đủ điều kiện tại điểm kiểm tra trước"] --> B["Có dấu hiệu mới hoặc thiếu bằng chứng bắt buộc"]
    B --> C["Nghi vấn đang giữ: chặn bàn giao đúng kiện"]
    C --> D{"Kết quả xác minh bằng chứng?"}
    D -->|"Xác nhận vi phạm"| E["Tiếp tục giữ và chuyển hồ sơ xử lý"]
    D -->|"Chưa đủ căn cứ"| F["Giữ và giao việc xác minh bổ sung"]
    F --> D
    D -->|"Xác minh cảnh báo sai"| G["Chờ quyết định đúng thẩm quyền"]
    G --> H{"Còn khóa khác hoặc thiếu điều kiện?"}
    H -->|"Có"| F
    H -->|"Không"| I["Cho phép bước tiếp theo; vẫn kiểm tra trước giao"]
```

Một kết quả đạt chỉ có giá trị ở phạm vi và điểm kiểm tra đã xác định. Nó không cam kết rằng mọi chặng sau đều đạt.

### 5.2. Điều kiện trước khi ghi nhận giao thành công

Tại thời điểm chấp nhận kết quả giao, hệ thống cần kiểm tra đồng thời:

- Đúng kiện thuộc vận đơn và lần giao đang xử lý.
- Các kiểm tra bắt buộc cho điểm giao đã có kết quả hợp lệ.
- Không còn hồ sơ giữ hoặc khóa dừng có hiệu lực đối với kiện.
- Bằng chứng giao hàng, người nhận và phạm vi kiện được bàn giao phù hợp.
- Quy tắc giao một phần và nghĩa vụ COD tương ứng đã được đáp ứng.

Nếu một điều kiện không thỏa mãn, không tạo kết quả thành công chỉ vì có ảnh chữ ký. Lưu yêu cầu bị từ chối và lý do để xử lý. Bằng chứng cho thấy hàng đã bị bàn giao thực tế trái khóa phải được ghi thành sự cố sau giao; không xóa sự kiện để làm hồ sơ có vẻ hợp lệ.

### 5.3. Quyền quyết định

| Vai trò giả định | Được thực hiện | Không được tự thực hiện |
|---|---|---|
| Nhân viên kho hoặc người giao | Ghi quan sát, dừng ngay kiện nghi vấn, bổ sung bằng chứng, đề nghị xác minh | Xóa cảnh báo hoặc tự cho kiện của mình tiếp tục sau khi đã lập hồ sơ giữ |
| Người kiểm tra được chỉ định | Ghi kết luận điều kiện dựa trên hồ sơ và kiểm tra được giao | Biến kết luận chuyên môn thành quyền giao nếu chưa có quyền quyết định |
| Điều phối viên được ủy quyền xử lý điều kiện | Xác nhận giữ; quyết định tiếp tục khi có bằng chứng cảnh báo sai, đúng phạm vi và không còn khóa khác | Cho kiện đã xác nhận vi phạm đi tiếp chỉ bằng một ghi chú “đã duyệt” |
| Nhân viên đối soát COD | Đối chiếu khoản phải thu, đã thu, đã nộp; mở sai lệch | Sửa kết quả điều kiện hoặc POD để làm khớp tiền |

Chính sách giả định yêu cầu người xác minh cảnh báo sai khác người tạo quan sát ban đầu. Quyền được kiểm tra tại thời điểm quyết định. Một lệnh tiếp tục phải tham chiếu hồ sơ giữ, bằng chứng, lý do, người duyệt và phạm vi kiện; không dùng một nút “mở tất cả”.

Với vi phạm đã xác nhận, bài học dừng ở việc giữ và chuyển hồ sơ cho quy trình xử lý được phê duyệt. Không có cơ chế miễn trừ điều kiện để giao cho xong.

## 6. Bảng quyết định dừng giao

| Tình huống tại điểm kiểm tra | Quyết định trước mắt | Bằng chứng/công việc tiếp theo | Điều không được suy ra |
|---|---|---|---|
| Đúng kiện, đủ kết quả đạt, không có khóa | Có thể đi bước nghiệp vụ tiếp theo nếu các điều kiện khác cũng đạt | Lưu kết quả theo điểm kiểm tra | Đạt hôm qua bảo đảm đạt hôm nay |
| Quan sát dấu hiệu vi phạm | Dừng kiện, mở hồ sơ giữ | Ghi điều kiện nghi vấn, người giữ, ảnh và yêu cầu xác minh | Người giao phải tự kết luận nguyên nhân |
| Ảnh mờ, hồ sơ thiếu hoặc mã không khớp | Dừng để làm rõ | Bổ sung bằng chứng, xác minh định danh | Không chứng minh được vi phạm tức là được giao |
| Vi phạm đã được xác nhận | Tiếp tục giữ, chặn giao | Chuyển đúng đầu mối quyết định bước sau | Khách đồng ý nhận là đủ để gỡ khóa |
| Cảnh báo được chứng minh là gắn nhầm kiện | Chưa tự mở khóa | Lưu bản đính chính có tham chiếu, quyết định đúng thẩm quyền | Xóa sự kiện gốc hoặc dùng cùng quyết định cho kiện khác |
| Đã có quyết định tiếp tục nhưng phát sinh cảnh báo mới | Dừng theo cảnh báo mới | Mở hoặc liên kết hồ sơ mới, đánh giá ảnh hưởng | Quyết định cũ bao phủ mọi sự kiện tương lai |
| Phát hiện sau khi có bằng chứng đã bàn giao thực tế | Mở sự cố sau giao và chặn các thao tác tiếp theo còn khả thi | Đối chiếu POD, thời gian, người liên quan, tiền thu hộ | Chuyển lùi trạng thái là đã thu hồi được kiện |

Quá thời hạn xử lý chỉ làm phát sinh nhắc việc và chuyển cấp cho người chịu trách nhiệm. Không có quy tắc “chờ lâu thì tự mở khóa”. Mốc xử lý cụ thể là tham số chính sách cần chủ nghiệp vụ phê duyệt, không được BA tự đặt thành cam kết dịch vụ.

## 7. Nhật ký quét mã: trùng, muộn và mất kết nối

### 7.1. Quét trùng

Phân biệt gửi lại cùng sự kiện và một quan sát mới:

- Cùng mã sự kiện được gửi nhiều lần do thử lại đồng bộ: chỉ áp dụng tác động nghiệp vụ một lần; vẫn có thể lưu dấu vết nhận lại.
- Mã sự kiện khác nhưng cùng kiện, cùng điểm quét: không xóa chỉ vì giống nhau. Đó có thể là kiểm tra lại với bằng chứng mới.
- Hai quan sát liên quan cùng sự cố: liên kết về hồ sơ giữ hiện hành khi phù hợp, không nhân đôi nghĩa vụ xử lý hay nhân đôi khoản COD.

Kết quả nghiệp vụ cần kiểm thử là một khóa có hiệu lực đúng phạm vi, không phải chỉ kiểm đếm số dòng nhật ký.

### 7.2. Sự kiện đến sai thứ tự

Không dùng “bản ghi đến sau cùng thắng”. Lưu thời điểm quan sát và thời điểm nhận riêng, kèm phiên bản xử lý của hồ sơ. Khi có xung đột, đối chiếu quan hệ với lần giao, nguồn bằng chứng và quyết định đã có; không chỉ so đồng hồ thiết bị.

Ví dụ bản quét “đã nhận ở trung chuyển” xảy ra trước cảnh báo nhưng đến máy chủ sau. Bản quét được bổ sung vào lịch sử vị trí, không được gỡ khóa đang mở. Nếu một kết quả giao đến muộn có vẻ xảy ra trước cảnh báo, hệ thống phải đối chiếu POD và diễn biến thực tế: giao thật trước phát hiện hay cập nhật sai? Trong thời gian chưa rõ, giữ hồ sơ xung đột và không tự coi vận đơn hoàn tất.

### 7.3. Mất kết nối và đồng bộ lại

Khi người giao phát hiện dấu hiệu trong lúc mất mạng, thiết bị cần thể hiện dừng cục bộ và không cho thao tác giao thành công trên thiết bị đó. Quy trình vận hành phải yêu cầu người đang giữ hàng không bàn giao và thông báo qua đầu mối được quy định khi có thể.

Không tuyên bố khóa cục bộ đã có hiệu lực trên mọi hệ thống. Một thiết bị khác có thể chưa biết sự kiện. BA phải nêu giới hạn này và yêu cầu các thao tác bàn giao cuối cùng được máy chủ kiểm tra lại trước khi chấp nhận kết quả; không có xác nhận điều kiện hiện hành thì chờ, không suy từ bộ nhớ cũ rằng kiện được phép giao.

Khi đồng bộ lại:

1. Tiếp nhận sự kiện và bằng chứng theo mã định danh ổn định.
2. Ghi nhận trạng thái đồng bộ, phát hiện gửi trùng và xung đột.
3. Đối chiếu các sự kiện đã được máy chủ chấp nhận trong khoảng gián đoạn.
4. Duy trì khóa nếu chưa giải quyết đủ căn cứ; hiện rõ trạng thái đã được máy chủ xác nhận cho người giữ hàng.
5. Nếu có dấu hiệu giao thực tế trái khóa, chuyển xử lý sự cố, không tự sửa lịch sử thành một chuỗi hợp lệ giả tạo.

Điểm cần nghiệm thu là tác động đến việc giữ và giao kiện, không phải chỉ là “API đồng bộ trả thành công”.

## 8. Sản phẩm mẫu: dừng một kiện, giao một phần

### 8.1. Dữ kiện

Đơn giả định `DH-840` gồm hai bộ tranh giấy trang trí, mỗi bộ đóng thành một kiện. `VD-840` liên kết hai kiện với cùng lần giao `LG-840-01`. Tiền tệ là VND; không có phí khác, giảm giá hoặc khoản trả trước.

| Kiện | Hàng | COD phân bổ trước lần giao | Chính sách |
|---|---|---:|---|
| K-840-A | Bộ tranh hình lá trang trí | 360.000 | MG-DECOR-v3 |
| K-840-B | Bộ tranh hình mây trang trí | 240.000 | MG-DECOR-v3 |
| Tổng đơn | Hai bộ tranh | 600.000 | Giao một phần đã được người có thẩm quyền cho phép trước khi đi giao |

Quyền giao một phần đã có trong hồ sơ, người nhận xác nhận nhận A, và phân bổ COD được chốt theo từng kiện. Những dữ kiện này chỉ cho phép xử lý phần A nếu A đủ điều kiện; không cho phép giao B đang bị dừng.

### 8.2. Dòng sự kiện

| Mốc minh họa | Sự kiện | Cách hệ thống phải hiểu |
|---|---|---|
| 08:00 | Kho bàn giao hai kiện cho người giao, đủ bằng chứng kiểm tra theo điểm xuất kho | Ghi người giữ mới và kết quả xuất kho của từng kiện |
| 09:05 | Một bản quét nhận trung chuyển thực tế từ 07:20 mới đến máy chủ | Bổ sung lịch sử, không thay người giữ hiện tại bằng người ở mốc cũ |
| 09:10 | Trước điểm giao, người giao thấy vùng đánh dấu của B có nếp gập; thiết bị đang mất mạng | Dừng B cục bộ, tạo quan sát DK-02 và hồ sơ chờ đồng bộ |
| 09:14 | Có mạng, sự kiện E-B-17 và ảnh được gửi hai lần do thử lại | Nhận một tác động dừng B; lần gửi lại không tạo hai sự cố độc lập |
| 09:16 | Một kết quả đạt của B tại xuất kho 07:50 đến muộn | Lưu ở mốc xuất kho; không phủ nhận dấu hiệu mới 09:10 |
| 09:22 | Người kiểm tra được chỉ định xác nhận B vi phạm DK-02 | Giữ B, liên kết kết luận với quan sát, chặn bàn giao cho người nhận |
| 09:25 | A có đủ kiểm tra tại giao, không có khóa; người nhận xác nhận nhận A | Chỉ A có POD và kết quả giao thành công |
| 09:27 | Người giao ghi đã thu 360.000 theo A | Tạo một khoản thu gắn đúng phần giao, không ghi đã thu đủ 600.000 |
| 11:00 | Điểm giữ nhận B, có xác nhận của bên giao và nhận | Chuyển trách nhiệm giữ B, giữ nguyên hồ sơ vi phạm |

Các mốc trên phục vụ đối chiếu dữ liệu học tập, không phải định mức thời gian vận hành. Bằng chứng xuất kho đạt không đủ để kết luận bên nào làm biến dạng hộp trên chặng sau. Cần giữ chuỗi bàn giao và dữ liệu liên quan trước khi xem xét trách nhiệm.

### 8.3. Trạng thái và COD sau lần giao

- `K-840-A`: đã giao, có POD chỉ rõ mã kiện A và người nhận; số tiền phải thu của phần đã giao là 360.000.
- `K-840-B`: chưa giao, vi phạm đã xác nhận, đang được giữ tại điểm đã nhận trách nhiệm.
- `LG-840-01`: kết quả theo kiện là A thành công, B dừng vì điều kiện; không gom thành “khách từ chối cả đơn”.
- `VD-840`: giao một phần, còn B chờ xử lý; chưa hoàn tất toàn bộ.
- `DH-840`: đã thực hiện phần A; phần B còn chờ quyết định, chưa mặc định hủy.

Đối chiếu COD tại thời điểm này:

```text
COD gốc của đơn                     = 600.000
Phần gắn với kiện đã giao A          = 360.000
Phần gắn với kiện chưa giao B        = 240.000
Đã thu từ người nhận                 = 360.000
Chênh lệch thu của phần đã giao      = 360.000 - 360.000 = 0
```

Khoản 240.000 của B chưa được thu trong lần giao này và vẫn gắn với phần chưa thực hiện. Đây không phải khoản người giao thiếu nộp. Nó cũng chưa phải doanh thu bị hủy hay khoản phải hoàn cho khách.

Nếu bảng kê người giao nộp chỉ ghi 350.000 sau khi đã thu 360.000, chênh lệch nộp là `360.000 - 350.000 = 10.000`. Phải mở sai lệch COD 10.000 để đối soát riêng, không đổi B thành “đã giao” hoặc sửa số đã thu của A để làm bằng bảng kê. Khi chưa có chứng từ nộp tiền thì ghi “chưa đối soát nộp”, không kết luận thiếu tiền.

Bằng chứng giao hàng, khoản thu và khoản nộp là ba hồ sơ khác nhau. Một ảnh có người nhận không chứng minh đã thu tiền; một khoản nộp tiền không chứng minh B đã được giao hợp lệ.

Nếu hồ sơ không cho phép giao một phần hoặc chưa có phân bổ tiền được duyệt, người giao không tự chia số COD. Hệ thống giữ phần chưa đủ căn cứ để xin quyết định; không suy rằng mọi trường hợp hai kiện đều có thể xử lý như ví dụ.

### 8.4. Ba lựa chọn thiết kế và nhánh biên

1. **Khóa theo kiện, tổng hợp lên vận đơn:** đầu ra giữ riêng A đã giao và B đang giữ; nhờ vậy POD của A không trở thành bằng chứng giao B. Hồ sơ giữ của B phải liên kết `E-B-17`, DK-02, `MG-DECOR-v3`, ảnh, người kết luận và điểm giữ hiện hành.
2. **Tách sự kiện, kết luận và quyết định:** quan sát 09:10 tạo dừng, kết luận 09:22 xác nhận vi phạm, còn quét 11:00 chỉ cập nhật bàn giao trách nhiệm khi đủ xác nhận. Thiết kế này không cho một quét nhận kho hoặc kết quả đạt cũ đóng hồ sơ điều kiện.
3. **Tách sổ giao hàng và sổ tiền:** POD chỉ cho A, khoản thu 360.000 gắn A, còn khoản nộp có chứng từ riêng. Vì thế hệ thống xác định được 240.000 chưa đến bước thu và 10.000 chênh lệch nộp ở nhánh minh họa, thay vì gộp thành một khoản thiếu 250.000.

**Nhánh biên cần khóa trong đặc tả:** Nếu cùng lúc có yêu cầu giao B và kết luận giữ B, máy chủ phải kiểm tra hồ sơ điều kiện hiện hành tại lúc chấp nhận chuyển trạng thái. Khi khóa đã có hiệu lực mà chưa được giải quyết, yêu cầu giao hợp lệ bị chặn và lưu lý do; nếu POD chứng minh bàn giao thực tế trái khóa, mở sự cố sau giao thay vì xóa POD hoặc giả lập hàng đã quay lại kho. Bộ đầu ra hoàn chỉnh của ca này gồm trạng thái từng đối tượng ở mục 8.3, hồ sơ bằng chứng ở bảng sự kiện và các tiêu chí AC tại mục 9.

## 9. Yêu cầu nghiệp vụ và tiêu chí nghiệm thu

Các tiêu chí cần kiểm tra từ nhật ký quét, hồ sơ giữ, POD, bảng kê COD và kết quả hiển thị cho người vận hành.

| Mã | Bối cảnh và thao tác | Kết quả chấp nhận được |
|---|---|---|
| AC-01 | Kiện đang đi giao, phát hiện dấu hiệu DK-02 trước bàn giao | Mở hồ sơ giữ đúng kiện; hiển thị lý do, người giữ và việc chờ xử lý; chặn thành công giao kiện đó |
| AC-02 | Có quan sát nhưng ảnh không đủ đọc | Kết quả là chưa xác định và tiếp tục giữ; không mặc định đạt hoặc kết luận vi phạm chỉ từ ảnh mờ |
| AC-03 | Gửi E-B-17 hai lần | Chỉ một tác động nghiệp vụ, một tham chiếu quan sát; không nhân đôi khóa, giao việc hoặc COD |
| AC-04 | Kết quả đạt tại xuất kho đến sau cảnh báo tại giao | Cả hai mốc còn trong lịch sử; khóa mới vẫn hiệu lực; không chuyển điều kiện thành đạt theo thứ tự nhận |
| AC-05 | Người tạo cảnh báo tự yêu cầu mở khóa | Yêu cầu bị từ chối theo quyền; lưu người yêu cầu và lý do; hồ sơ giữ không thay đổi |
| AC-06 | Có bằng chứng cảnh báo sai và người được ủy quyền quyết định tiếp tục | Chỉ xử lý hồ sơ và kiện được chỉ rõ; lưu đủ căn cứ; chỉ cho tiếp tục nếu không còn khóa hay điều kiện thiếu khác |
| AC-07 | B đã xác nhận vi phạm, người nhận đề nghị vẫn lấy | Không chấp nhận giao B; ghi ý kiến vào hồ sơ nếu cần, không xem là thẩm quyền miễn điều kiện |
| AC-08 | Phát hiện khi mất mạng | Thiết bị chặn giao cục bộ, hiển thị chưa đồng bộ; sau kết nối hồ sơ được đối chiếu và không mất bằng chứng |
| AC-09 | Đang có khóa giữ, gửi POD hoặc quét “giao thành công” | Không chấp nhận kết quả hợp lệ; lưu yêu cầu bị chặn. Nếu có giao thực tế thì mở sự cố, không xóa dấu vết |
| AC-10 | A giao thành công, B dừng, giao một phần đã được phép | POD chỉ gồm A; lần giao và vận đơn thể hiện giao một phần; B không thừa hưởng kết quả A |
| AC-11 | Đã thu 360.000 cho A, B chưa giao | Khoản thu đúng 360.000; 240.000 của B là phần chưa thu theo phần chưa thực hiện, không phải thiếu nộp |
| AC-12 | Đã thu 360.000, chứng từ nộp 350.000 | Mở chênh lệch 10.000, giữ nguyên POD và kết quả điều kiện; không tự xóa sai lệch bằng sửa số tiền |
| AC-13 | Bàn giao B đang giữ sang kho nhận | Chỉ chuyển trách nhiệm khi đủ xác nhận theo chính sách; khóa điều kiện vẫn còn; hồ sơ giữ đi theo kiện |
| AC-14 | Hết mốc xử lý nội bộ mà chưa có kết luận | Nhắc việc/chuyển cấp; không tự giao, tự hoàn hay tự đóng hồ sơ |
| AC-15 | Phát hiện mới sau một quyết định tiếp tục hợp lệ trước đó | Cảnh báo mới tạo chặn mới; quyết định cũ không gỡ được cảnh báo mới |

Ngoài trường hợp đơn lẻ, cần kiểm tra hai thao tác gần đồng thời: một bên gửi kết quả giao, một bên xác nhận giữ. Hệ thống phải kiểm tra điều kiện hiện hành khi chấp nhận chuyển trạng thái và lưu thứ tự xử lý được máy chủ xác nhận. Không được kết thúc bằng hai kết quả hợp lệ mâu thuẫn: vừa giao thành công theo quy trình, vừa có khóa dừng có hiệu lực trước đó chưa được giải quyết.

Giao diện tối thiểu phải giúp người giữ hàng trả lời ngay: kiện nào bị dừng, lý do gì, đang chờ ai, bằng chứng nào còn thiếu và quyết định nào đang có hiệu lực. Thông báo “không thể cập nhật” không đủ để vận hành thực hiện đúng.

## 10. Đối chiếu bổ sung cho sản phẩm mẫu

Các phép đối chiếu sau chỉ dùng DH-840, không cộng dồn với ca khác:

| Thao tác hoặc đề xuất cần phản biện | Kết quả thiết kế phải giữ được |
|---|---|
| Lấy bản quét xuất kho đạt đến sau E-B-17 làm trạng thái hiện tại | Không chấp nhận vì kết quả quá khứ sẽ xóa cảnh báo mới; lưu riêng thời điểm phát sinh, thời điểm nhận và điểm kiểm tra, không đóng hồ sơ giữ tại giao |
| Dùng POD chỉ có VD-840, thiếu danh sách kiện, để ghi thành công A và B | Chưa đủ căn cứ; xác minh A thực nhận, B chưa bàn giao, phạm vi POD, quyền giao một phần và COD. Chỉ chấp nhận phần có bằng chứng phù hợp, giữ phần mâu thuẫn để xử lý |
| Quét nhận B vào kho rồi xóa khóa vì không còn trên tuyến | Cập nhật vị trí và người giữ khi đủ xác nhận, nhưng giữ nguyên khóa DK-02; rời tuyến không chứng minh điều kiện đã đạt |
| Gộp 240.000 chưa thu của B và 10.000 chênh lệch nộp | Không gộp; B chưa được thực hiện, còn chênh lệch nộp phải so 360.000 đã thu với 350.000 có chứng từ nộp |
| Tự mở khóa khi quá hạn hoặc dùng quyền phê duyệt cũ | Khi chạy nhắc việc, hồ sơ vẫn giữ và có đầu mối nhận chuyển cấp. Khi tài khoản đã mất quyền gửi quyết định, từ chối và ghi dấu vết dù trước đây được duyệt |

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Đặt một trạng thái “hàng lỗi” chung cho cả VD-840 | Trộn cấp kiện với vận đơn làm A bị dừng theo B hoặc B được giao theo A | Sai: cập nhật cả vận đơn thành đã giao. Đúng: lưu A thành công, B giữ, vận đơn giao một phần |
| Ảnh mờ nhưng chọn “đạt” vì không nhìn thấy lỗi | Nhầm thiếu bằng chứng với bằng chứng đạt; kiện không được xác minh vẫn được bàn giao | Ghi chưa xác định, giữ và giao việc bổ sung ảnh gắn đúng kiện, điểm kiểm tra, người tạo |
| Dùng sự kiện nhận cuối cùng để ghi đè điều kiện hiện tại | Quét xuất kho đến muộn có thể vô hiệu hóa cảnh báo tại giao | Giữ cả hai thời điểm và phạm vi kiểm tra; bổ sung lịch sử, chỉ giải quyết hồ sơ giữ bằng quyết định có căn cứ |
| Gửi lại E-B-17 tạo thêm hồ sơ và giao việc | Chưa phân biệt gửi lại với quan sát mới; điều phối phải xử lý hai lần cùng sự cố | Áp dụng tác động một lần theo mã sự kiện, liên kết lần nhận lại; không loại sự kiện mới chỉ vì cùng kiện |
| Quét nhận kho tự xóa khóa điều kiện | Nhầm thay đổi vị trí/người giữ với quyền tiếp tục giao | Tách hai trục trạng thái; bàn giao phải mang theo hồ sơ giữ, chỉ chuyển trách nhiệm sau xác nhận theo chính sách |
| Coi khóa trên thiết bị mất mạng đã bảo vệ toàn hệ thống | Thiết bị khác chưa có cảnh báo có thể tiếp tục dùng trạng thái cũ | Hiện rõ chưa đồng bộ, dừng cục bộ và kiểm tra điều kiện hiện hành tại máy chủ trước khi chấp nhận giao |
| Dùng một chữ ký POD để xác nhận đã giao mọi kiện và thu đủ COD | POD không chỉ rõ phạm vi và không thay chứng từ thu/nộp; tạo giao khống hoặc quy thiếu tiền sai | POD liệt kê kiện thực nhận; đối chiếu riêng phải thu của phần đã giao, đã thu và đã nộp có chứng từ |
| Quá hạn thì tự mở khóa hoặc cho người tạo cảnh báo tự duyệt | Lẫn áp lực hoàn thành với thẩm quyền; mất kiểm soát sự cố và dấu vết kiểm tra | Chỉ nhắc việc/chuyển cấp khi quá mốc; kiểm tra quyền hiện hành, người xác minh độc lập và các khóa còn mở |

## Bài thực hành

Bốn bài là các ca **độc lập**, chỉ dùng tranh giấy trang trí đóng hộp và quy ước ngoại quan/nhận diện `MG-DECOR-v3` của bài. Không cộng tiền, sự kiện hoặc hồ sơ giữ giữa các bài.

### Bài 1. Khoanh đúng phạm vi dừng

**Đầu vào:** `DH-921` có `K-921-A` và `K-921-B` trên `VD-921`, lần giao `LG-921-01`. COD đã được duyệt phân bổ A 180.000 VND, B 120.000 VND, không phí khác. Giao một phần đã được phép. A đạt đủ kiểm tra, không khóa; người nhận xác nhận nhận A và trả đúng 180.000 VND, có POD và chứng từ thu gắn A. B chưa đối chiếu được mã hồ sơ điều kiện DK-03 và chưa bàn giao.

**Đầu ra:** Lập bảng kết quả cho hai kiện, vận đơn, lần giao và đơn hàng; nêu phần COD được ghi nhận đã thu, phần chưa thu và hai bằng chứng tối thiểu cần bổ sung cho hồ sơ giữ B. Không kết luận B vi phạm đã xác nhận chỉ vì thiếu liên kết.

### Bài 2. Khóa khi quét trùng, muộn và mất mạng

**Đầu vào:** `K-922` đang đi giao, chưa có POD. Thiết bị mất mạng ghi `E-922-07` lúc 10:10 vì không đọc rõ tem DK-01, tạo dừng cục bộ. Máy chủ nhận cùng sự kiện lúc 10:15 và nhận lại nguyên mã đó lúc 10:17. Bản kiểm tra đạt tại xuất kho xảy ra 08:30 nhưng đến máy chủ 10:16. Chưa ai xác minh cảnh báo sai hay quyết định tiếp tục. Một thiết bị khác xin ghi thành công lúc 10:18.

**Đầu ra:** Viết bảng tác động của bốn lần máy chủ nhận dữ liệu/yêu cầu trên; nêu trạng thái kiểm soát hiện hành, giới hạn của khóa trước 10:15 và một tiêu chí Given–When–Then kiểm tra yêu cầu 10:18.

### Bài 3. Phân loại đúng sai lệch COD

**Đầu vào:** `DH-923` có A và B là hai kiện của `VD-923`. Giao một phần và phân bổ COD đã được duyệt: A 275.000 VND, B 125.000 VND, không phí hay trả trước. A đã giao hợp lệ, POD chỉ A, có chứng từ thu 275.000 VND. B chưa giao và đang giữ vì nghi vấn DK-02. Chứng từ nộp ghi 265.000 VND.

**Đầu ra:** Tính phần chưa thu theo phần chưa thực hiện, chênh lệch thu của phần đã giao và chênh lệch nộp. Lập bảng ba nguồn bằng chứng POD/thu/nộp với thông tin đối chiếu cần có; nêu hồ sơ nào phải mở và những dữ liệu nào không được sửa chỉ để cân tiền.

### Bài 4. Quyết định có thẩm quyền nhưng vẫn còn khóa khác

**Đầu vào:** `K-924` có hồ sơ giữ `H-924-A` do nghi vấn DK-03. Người N1 ghi quan sát; người V2 khác N1 đã xác minh bằng chứng `C-924` rằng liên kết mã bị nhập nhầm, cảnh báo DK-03 là sai. D1 đã bị thu hồi quyền trước lúc gửi quyết định; D2 còn quyền xử lý đúng phạm vi. Một hồ sơ mới `H-924-B` về nghi vấn DK-02 của chính kiện này vẫn chưa đủ bằng chứng và đang mở. Mốc xử lý `H-924-B` đã quá hạn. Kho W3 mới quét nhận kiện, chưa xác nhận nhận trách nhiệm; chính sách yêu cầu xác nhận bên nhận trước khi chuyển trách nhiệm khỏi N1. Chưa có POD.

**Đầu ra:** Viết bảng quyết định cho yêu cầu của D1, xử lý `H-924-A` bởi D2, tác vụ quá hạn của `H-924-B` và quét nhận W3. Nêu người chịu trách nhiệm hiện tại, trạng thái cuối cùng của từng hồ sơ, quyền giao kiện và tối thiểu ba tiêu chí Given–When–Then để nghiệm thu. Không tự đặt thời hạn mới hoặc cho giao nhằm đóng sự cố.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** A đã giao hợp lệ, B chưa giao và nghi vấn đang giữ do DK-03; `LG-921-01` ghi A thành công/B dừng, `VD-921` giao một phần, `DH-921` thực hiện phần A và phần B chờ xử lý. Ghi thu 180.000 VND cho A, còn 120.000 VND gắn B chưa thực hiện, không ghi thiếu nộp. Hồ sơ B cần ít nhất nhật ký quét định danh kiện và bản đối chiếu mã hồ sơ/phiên bản chính sách có người xác minh; kèm người giữ hiện tại và tham chiếu bằng chứng. Thiếu liên kết chỉ đủ để dừng làm rõ, chưa chứng minh bản thân hàng vi phạm.

**Bài 2.**

| Máy chủ nhận | Tác động đúng |
|---|---|
| 10:15: E-922-07 | Ghi quan sát, hồ sơ giữ và khóa hiện hành cho K-922; xác nhận đã đồng bộ cho thiết bị |
| 10:16: kiểm tra xuất kho 08:30 | Bổ sung lịch sử điểm xuất kho, không đóng cảnh báo mới tại giao |
| 10:17: E-922-07 gửi lại | Một tác động nghiệp vụ; không nhân đôi khóa hoặc giao việc |
| 10:18: yêu cầu thành công từ thiết bị khác | Từ chối kết quả giao hợp lệ vì còn khóa, lưu yêu cầu và lý do |

Trạng thái là nghi vấn đang giữ, chưa phải vi phạm đã xác nhận. Trước 10:15, khóa mới chỉ có tác động cục bộ trên thiết bị phát hiện, không thể khẳng định hệ thống khác đã biết. **Given** máy chủ đã nhận E-922-07 và chưa có quyết định giải quyết, **When** thiết bị khác xin thành công, **Then** kiện không có kết quả giao hợp lệ, khóa giữ còn nguyên và nhật ký nêu lý do từ chối. Đây là kiểm tra tác động vận hành, không chỉ kiểm tra đồng bộ thành công.

**Bài 3.** Phần chưa thu do B chưa giao là 125.000 VND; chênh lệch thu của phần đã giao là `275.000 - 275.000 = 0`; chênh lệch nộp là `275.000 - 265.000 = 10.000 VND`. Không cộng 125.000 vào thiếu nộp vì khoản đó chưa được thu từ người nhận.

| Nguồn | Nội dung phải đối chiếu |
|---|---|
| POD | VD-923, lần giao liên quan, đúng kiện A, người nhận và kết quả bàn giao |
| Chứng từ thu | A, lần giao tương ứng POD, người thu, 275.000 VND, tham chiếu giao dịch |
| Chứng từ nộp | Người nộp/nhận, 265.000 VND, bảng kê liên kết đúng khoản thu và kỳ đối soát |

Mở sai lệch COD 10.000 để xác minh khoản nộp; tiếp tục hồ sơ giữ B riêng. Không sửa POD, chuyển B thành đã giao, đổi phân bổ COD đã duyệt hoặc hạ số đã thu xuống 265.000 chỉ để khớp bảng kê, vì chúng sẽ làm sai bản chất của ba hồ sơ bằng chứng.

**Bài 4.**

| Tình huống | Quyết định và trạng thái cần giữ |
|---|---|
| D1 gửi quyết định | Từ chối và lưu dấu vết vì không còn quyền ở thời điểm quyết định; không thay H-924-A |
| D2 xử lý H-924-A theo C-924 | Có thể giải quyết riêng cảnh báo sai H-924-A, lưu người duyệt/căn cứ/phạm vi; không cho giao K-924 vì H-924-B vẫn mở |
| Tác vụ quá hạn H-924-B | Nhắc việc/chuyển cấp với đầu mối phụ trách, tiếp tục giữ, không tự kết luận đạt |
| W3 quét nhận nhưng thiếu xác nhận trách nhiệm | Ghi vị trí quan sát và bàn giao chờ xác nhận; N1 chưa hết trách nhiệm theo chính sách đầu vào, không đóng hồ sơ giữ |

Sau quyết định hợp lệ của D2, H-924-A được giải quyết là cảnh báo sai, H-924-B vẫn nghi vấn đang giữ. Kiện chưa được giao, N1 vẫn chịu trách nhiệm trong khi chờ W3 xác nhận. Các tiêu chí có thể dùng:

1. **Given** D1 đã mất quyền, **When** D1 gửi quyết định cho H-924-A, **Then** từ chối, lưu người yêu cầu/lý do và không đổi hồ sơ.
2. **Given** C-924 do V2 xác minh và D2 còn quyền, **When** D2 giải quyết H-924-A, **Then** lưu căn cứ cảnh báo sai đúng hồ sơ, H-924-B còn mở và thao tác giao K-924 vẫn bị chặn.
3. **Given** H-924-B quá mốc, **When** tiến trình nhắc việc chạy, **Then** có việc chuyển cấp nhưng không tự mở khóa hoặc kết luận đạt.
4. **Given** W3 chưa xác nhận trách nhiệm, **When** chỉ có quét nhận, **Then** giao diện hiện chờ xác nhận, N1 không được hiển thị đã hết trách nhiệm và hai hồ sơ giữ không mất liên kết.

Các kết quả tách riêng quyền xử lý một cảnh báo, quyền giao kiện và sự chuyển giao trách nhiệm, nên không tạo một nút mở khóa bao trùm mọi vấn đề.

</details>

## Câu hỏi tự kiểm tra

1. Quan sát dấu hiệu, kết luận vi phạm và quyết định vận hành khác nhau ở điểm nào?
2. Vì sao một kiện vừa “đang đi giao” vừa “nghi vấn đang giữ” không phải dữ liệu mâu thuẫn?
3. Một ảnh chữ ký POD có tự chứng minh mọi kiện của vận đơn đã được giao và đã thu đủ COD không? Vì sao?
4. Hai lần gửi cùng mã sự kiện khác gì hai quan sát có mã khác nhau nhưng cùng kiện và điểm quét?
5. Điều gì phải làm khi cảnh báo đến muộn nhưng bằng chứng cho thấy kiện đã được bàn giao thực tế?
6. Vì sao hết mốc xử lý hoặc người nhận đồng ý nhận hàng không đủ để cho một kiện đang bị giữ tiếp tục giao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Quan sát ghi điều được thấy; kết luận đối chiếu bằng chứng với mã điều kiện/phiên bản; quyết định xác định hành động theo quyền. Tách ba lớp giúp không biến ảnh hoặc ý kiến người giao thành quyền tiếp tục giao.
2. “Đang đi giao” mô tả hành trình vật lý, “nghi vấn đang giữ” là kiểm soát quyền bàn giao. Khóa không tự vận chuyển kiện về kho, nên cần lưu đồng thời hai trục để phản ánh đúng thực tế.
3. Không. POD phải xác định phạm vi kiện và lần giao thực tế; chứng từ thu và nộp là bằng chứng khác. Chữ ký không khẳng định mọi kiện đều có mặt hoặc người nhận đã trả đủ tiền.
4. Cùng mã là gửi lại nên không áp dụng tác động nghiệp vụ lần nữa. Hai mã khác nhau có thể là kiểm tra mới với bằng chứng mới, cần giữ/đối chiếu và liên kết hồ sơ thay vì xóa chỉ vì cùng vị trí.
5. Đối chiếu POD, thời điểm phát sinh/nhận, người giữ và quyết định hiện hành; nếu giao trái quy tắc thì mở sự cố sau giao. Không chuyển lùi trạng thái để giả vờ hàng còn tại kho hoặc xóa sự kiện vì lịch sử thực tế vẫn cần được bảo toàn.
6. Quá mốc chỉ kích hoạt nhắc việc và chuyển cấp; ý kiến người nhận không thay quyền quyết định theo chính sách. Hồ sơ giữ chỉ được giải quyết bằng căn cứ và quyền hợp lệ, còn vi phạm đã xác nhận phải chuyển quy trình xử lý được phê duyệt, không được miễn điều kiện để giao cho xong.

</details>

## Checklist nghiệm thu

- [ ] Mỗi quan sát/khóa giữ có mã kiện cụ thể, đơn, vận đơn và lần giao liên quan nếu có; không dừng toàn tuyến theo một nhãn chung.
- [ ] Hồ sơ điều kiện lưu mã và phiên bản chính sách áp dụng, điểm kiểm tra và kết quả đạt/vi phạm/chưa xác định.
- [ ] Bằng chứng có nguồn, người tạo, thời điểm và liên kết đúng kiện; ảnh mờ hoặc thiếu liên kết không tạo kết quả đạt mặc định.
- [ ] Người giữ, vị trí, bên giao/nhận và việc bàn giao chờ xác nhận hiển thị được; quét nhận không tự xóa khóa.
- [ ] Máy chủ kiểm tra khóa và điều kiện hiện hành trước khi chấp nhận kết quả giao, kể cả thao tác gần đồng thời.
- [ ] Gửi lại cùng mã sự kiện chỉ có một tác động nghiệp vụ; quan sát mới khác mã không bị xóa chỉ vì cùng kiện/điểm quét.
- [ ] Sự kiện đến muộn giữ cả thời điểm phát sinh/nhận và không ghi đè cảnh báo mới bằng kết quả đạt cũ.
- [ ] Mất mạng hiển thị dừng cục bộ và chưa đồng bộ; sau kết nối có kiểm tra xung đột, bằng chứng và kết quả máy chủ xác nhận.
- [ ] Quyền được kiểm tra tại lúc quyết định, có căn cứ xác minh cảnh báo sai; xử lý một hồ sơ không vô hiệu các khóa khác hoặc cảnh báo mới.
- [ ] Giao một phần chỉ được ghi khi có quyền/phân bổ được duyệt; POD và kết quả chỉ rõ từng kiện thực nhận.
- [ ] Đối soát tách phải thu của phần đã giao, đã thu và đã nộp có chứng từ; chênh lệch mở hồ sơ riêng, không sửa POD/trạng thái để cân tiền.
- [ ] Quá mốc chỉ nhắc việc/chuyển cấp; phát hiện bàn giao thực tế trái khóa mở sự cố sau giao, không xóa hoặc giả lập lại lịch sử.

## Kết luận

Chất lượng của quy tắc dừng giao nằm ở việc khóa đúng kiện, giữ đúng bằng chứng và buộc quyết định đi qua đúng thẩm quyền. Phân tích cần nối được điều kiện sản phẩm với nhật ký quét, vị trí, người giữ, kết quả từng lần giao và tiền thu hộ. Khi sự kiện đến trễ, quét lặp hoặc thiếu kết nối, hệ thống vẫn phải giữ được lịch sử thực tế và ngăn một cập nhật thuận tiện biến thành quyền giao không có căn cứ.

## Tài liệu tham khảo

Các chuẩn dưới đây dùng để tra cứu dữ liệu sự kiện và truy xuất trong logistics. Chúng không quy định các điều kiện ngoại quan hư cấu DK-01 đến DK-03, quyền mở khóa hay mức COD của doanh nghiệp trong bài; các quy tắc đó phải được chủ nghiệp vụ phê duyệt riêng.

1. [GS1 — EPCIS Standard, Release 2.0](https://ref.gs1.org/standards/epcis/). Tra cứu mô hình sự kiện quan sát, ngữ cảnh nghiệp vụ và cách trao đổi dữ liệu sự kiện để rà soát hồ sơ quét/bàn giao làm bằng chứng.
2. [GS1 — Core Business Vocabulary Standard, Release 2.0](https://ref.gs1.org/standards/cbv/). Tra cứu từ vựng bước nghiệp vụ và tình trạng gắn với sự kiện EPCIS, hỗ trợ phân biệt bước vận hành với cách diễn giải tình trạng; không coi tên tình trạng là quyền giao hàng.
3. [GS1 — Global Traceability Standard, Release 2.0](https://ref.gs1.org/standards/global-traceability/). Tra cứu khung yêu cầu truy xuất đầu-cuối, liên kết đối tượng và thông tin qua các bên để rà soát tính liên tục của chuỗi bằng chứng.
