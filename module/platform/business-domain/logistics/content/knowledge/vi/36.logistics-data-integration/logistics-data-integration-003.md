# Ánh xạ trạng thái đối tác vào ý nghĩa vận hành nội bộ

> **Trọng tâm bài học:** Ánh xạ mã đối tác thành kết luận vận hành có điều kiện ở đúng cấp đơn hàng, kiện hàng, vận đơn và lần giao. **Nguyên tắc cốt lõi:** Chỉ cập nhật phần được bằng chứng xác nhận; quét gửi lại không tạo tác động lần hai, sự kiện tới muộn không tự ghi đè hiện tại và kết quả giao hàng luôn được tách khỏi thu hộ, chuyển trả COD.

## Mục tiêu học tập

- Phân biệt cấp đối tượng và phạm vi kiện trước khi xác định tác động của một mã đối tác.
- Thiết kế dòng ánh xạ có điều kiện, bằng chứng, phần được cập nhật và đầu mối xử lý ngoại lệ.
- Kiểm chứng kết quả khi quét trùng, sự kiện tới sai thứ tự hoặc thiết bị mất kết nối mà không tạo lịch sử vận hành giả.
- Tính kết quả giao một phần và chênh lệch COD từ nhật ký quét, POD và bảng kê theo từng kiện.
- Viết tiêu chí nghiệm thu kiểm tra cả thay đổi được phép, dữ liệu phải giữ nguyên và dấu vết giải thích quyết định.

## 1. Bài toán không nằm ở việc đổi tên trạng thái

Trong một mạng lưới logistics, cùng một kiện hàng có thể được xử lý bởi hệ thống tiếp nhận đơn, kho, đơn vị trung chuyển, đối tác giao chặng cuối và bộ phận đối soát thu hộ. Mỗi bên ghi nhận một phần của hành trình. Mã `DONE` của đối tác có thể có nghĩa là hoàn tất một tác vụ trên ứng dụng, giao xong một kiện, giao xong cả vận đơn hoặc kết thúc một chuyến. Nếu nội bộ luôn đổi `DONE` thành “Đã giao”, kho có thể ngừng truy tìm kiện còn thiếu, chăm sóc khách hàng có thể báo giao đủ và bộ phận tài chính có thể tính nhầm tiền phải thu hộ.

Ánh xạ trạng thái là xác định **một thông điệp của đối tác chứng minh điều gì trong vận hành nội bộ, ở cấp đối tượng nào, với điều kiện và bằng chứng nào**. Kết quả không nhất thiết là đổi trạng thái. Nó có thể là bổ sung một lần giao, ghi nhận một khoản thu, đưa sự kiện vào hàng chờ xác minh hoặc báo mâu thuẫn để người phụ trách xử lý.

Bài học này tập trung vào yêu cầu nghiệp vụ cho tích hợp trạng thái logistics. Không đi sâu vào cách xây API hay hạ tầng truyền tin. Mọi mã đối tác, tên dịch vụ và dữ liệu bên dưới đều là giả lập cho dịch vụ vận chuyển hàng hóa thông thường.

## 2. Chốt đối tượng trước khi chốt mã trạng thái

### 2.1. Bốn đối tượng dễ bị gộp nhầm

| Đối tượng | Ý nghĩa trong ví dụ | Trạng thái có thể mô tả | Không được tự suy ra |
|---|---|---|---|
| Đơn hàng | Yêu cầu thương mại của người gửi, có thể được chia thành nhiều kiện | Chưa giao, giao một phần, giao đủ theo các kiện phải giao | Một kiện đã giao không chứng minh cả đơn đã giao |
| Kiện hàng | Đơn vị vật lý có mã định danh riêng, được quét và bàn giao | Đã nhận tại kho, đang trung chuyển, đang giao, đã giao, đang hoàn | Nhãn đã in không chứng minh kiện đã rời kho |
| Vận đơn | Chứng từ hoặc mã theo dõi theo hợp đồng vận chuyển | Đã tạo, đã tiếp nhận, đang thực hiện, hoàn tất theo phạm vi dịch vụ | Không mặc định một vận đơn luôn có đúng một kiện |
| Lần giao | Một lần thực hiện giao một hoặc nhiều kiện cho người nhận | Đang thực hiện, không thành công, thành công, kết thúc một phần | Một lần giao thất bại không đồng nghĩa đơn hàng thất bại vĩnh viễn |

Một vận đơn có thể bao gồm nhiều kiện; một kiện có thể có nhiều lần giao. Một chuyến giao lại chứa nhiều vận đơn. Vì vậy, điều đầu tiên cần hỏi đối tác không phải “mã này đổi thành gì?” mà là “mã này gắn với đối tượng nào?”.

Nếu đối tác chỉ gửi mã vận đơn, nội bộ phải có quan hệ đã được xác nhận giữa vận đơn và các kiện thuộc nó. Không lấy một mã vận đơn đã tái sử dụng hoặc một mã kiện không thuộc tài khoản dịch vụ hiện tại để cập nhật hàng hóa.

### 2.2. Không ép mọi ý nghĩa vào một trường trạng thái

Một kiện đã được giao có thể vẫn chưa thu đủ COD; một khoản COD đã thu có thể chưa được đối tác chuyển trả. Các sự thật này không loại trừ nhau.

Một mô hình phân tích gọn nhưng đủ dùng cần tách ít nhất:

| Nhóm thông tin | Câu hỏi vận hành | Ví dụ giá trị |
|---|---|---|
| Vị trí và lần ghi nhận vật lý gần nhất | Kiện được quét ở đâu, vào lúc nào? | Kho K-B, điểm giao P-08 |
| Trách nhiệm giữ hàng | Đơn vị nào đã xác nhận nhận bàn giao? | Kho nội bộ, đối tác chặng cuối |
| Tiến trình giao nhận của kiện | Kiện đang ở nhánh đi giao hay nhánh hoàn? | Đang trung chuyển, đang giao, đã giao, đang hoàn |
| Kết quả từng lần giao | Lần giao cụ thể kết thúc ra sao? | Không liên hệ được, giao một phần, thành công |
| Bằng chứng giao hàng | Bằng chứng đã đủ và đã được xác thực theo thỏa thuận chưa? | Thiếu bằng chứng, chờ kiểm tra, hợp lệ, bị tranh chấp |
| Thu hộ | Đã ghi nhận thu bao nhiêu, thuộc nghĩa vụ nào? | Chưa thu, đã thu đủ, thu thiếu, chờ xác minh |
| Chuyển trả và đối soát COD | Tiền đã được kê, chuyển trả và khớp chưa? | Chưa kê, đã kê, đã nhận chuyển trả, có chênh lệch |

“Quét tại điểm giao” chỉ là một ghi nhận vị trí nếu không kèm nội dung bàn giao cho người nhận. “Đã ghi vào bảng kê COD” cũng không chứng minh tiền đã vào tài khoản của người gửi. BA cần nêu rõ giới hạn chứng minh của từng nguồn dữ liệu để các đội không diễn giải quá mức.

## 3. Xác định ý nghĩa nội bộ trước khi ánh xạ

### 3.1. Từ điển trạng thái kiện dùng trong bài

Các trạng thái dưới đây là mô hình minh họa, không phải bộ mã bắt buộc cho mọi doanh nghiệp.

| Trạng thái kiện nội bộ | Điều kiện nghiệp vụ tối thiểu | Việc chưa được kết luận |
|---|---|---|
| `CHO_BAN_GIAO` | Có yêu cầu vận chuyển hợp lệ, chưa có xác nhận tiếp nhận vật lý | Đối tác đang giữ hàng |
| `DOI_TAC_DA_NHAN` | Kiện được xác định và có bằng chứng nhận bàn giao của đối tác theo hợp đồng | Kiện đã tới trung tâm chia chọn |
| `DANG_TRUNG_CHUYEN` | Có sự kiện nhập, xuất hoặc di chuyển thuộc luồng trung chuyển được công nhận | Đã giao cho người nhận cuối |
| `CHO_GIAO` | Kiện đã vào điểm khai thác chặng cuối và được xác nhận chờ phân giao | Nhân viên giao đang mang kiện |
| `DANG_GIAO` | Có xác nhận xuất giao cho một lần giao xác định | Người nhận đã nhận hoặc đã thanh toán |
| `CHO_XU_LY_GIAO_LAI` | Lần giao chưa thành công và kiện còn ở quy trình xử lý tiếp | Đã quyết định hoàn hoặc chắc chắn sẽ giao lại |
| `DA_GIAO` | Kiện đã được giao cho người nhận hợp lệ với bằng chứng đáp ứng quy tắc dịch vụ | COD đã chuyển trả và đối soát xong |
| `DANG_HOAN` | Có quyết định hoàn hợp lệ và có ghi nhận thực hiện luồng hoàn theo quy trình đã thống nhất | Người gửi đã nhận lại hàng |
| `DA_HOAN` | Có xác nhận bàn giao hoàn cho bên nhận hoàn được phép | Tiền, cước và khiếu nại đều đã đóng |

Có thể lưu riêng “đã yêu cầu hoàn” trước khi kiện thực sự đi vào luồng hoàn. Không đổi `DANG_HOAN` chỉ vì khách hỏi thủ tục hoàn, cũng không đổi `DA_HOAN` vì đối tác tạo một mã vận đơn hoàn.

### 3.2. Hai trục cần phân biệt: vận hành và chất lượng thông tin

Một sự kiện mới có thể không đủ tin cậy để sửa tiến trình kiện. Trong trường hợp đó, giữ trạng thái vận hành đã được xác nhận và bổ sung cờ dữ liệu như:

- Chưa ánh xạ được mã đối tác.
- Thiếu bằng chứng hoặc thiếu phạm vi kiện.
- Có mâu thuẫn với sự kiện đã xác nhận.
- Thiếu đoạn hành trình hoặc có thời gian chưa đáng tin cậy.

Không dùng “Chờ xác minh” để xóa mất sự thật đã biết, chẳng hạn đang ở kho K-B. Cũng không giữ im lặng khiến nhân viên tưởng dữ liệu vẫn cập nhật đầy đủ. Màn hình vận hành nên hiển thị đồng thời tiến trình đã xác nhận, cảnh báo chất lượng và thời điểm cập nhật gần nhất.

### 3.3. Quan hệ chuyển trạng thái là đồ thị nghiệp vụ

Không xếp toàn bộ trạng thái thành một dãy số rồi luôn lấy giá trị “lớn nhất”. Luồng giao lại và luồng hoàn có nhánh, có điều kiện và có trách nhiệm phê duyệt khác nhau.

```mermaid
flowchart TD
    A["Chờ bàn giao"] -->|"Xác nhận nhận vật lý"| B["Đối tác đã nhận"]
    B -->|"Quét thuộc luồng trung chuyển"| C["Đang trung chuyển"]
    C -->|"Xác nhận tại điểm chặng cuối"| D["Chờ giao"]
    D -->|"Xuất giao theo lần giao"| E["Đang giao"]
    E -->|"Đúng kiện và POD hợp lệ"| F["Đã giao"]
    E -->|"Lần giao không thành công"| G["Chờ xử lý giao lại"]
    G -->|"Xuất giao lại có xác nhận"| E
    G -->|"Có quyết định và thực hiện hoàn"| H["Đang hoàn"]
    H -->|"Bàn giao cho bên nhận hoàn hợp lệ"| I["Đã hoàn"]
```

Sơ đồ thể hiện ý nghĩa thường gặp, không bắt buộc phải nhận được đủ mọi thông điệp trung gian. Nếu một sự kiện giao thành công đáp ứng điều kiện, đối tượng đúng và bằng chứng hợp lệ nhưng thiếu quét xuất giao, nội bộ có thể xác nhận đã giao đồng thời mở cảnh báo thiếu đoạn hành trình theo chính sách đã duyệt. Không tự tạo thêm một lần quét hoặc một lần bàn giao chưa từng xảy ra để làm lịch sử có vẻ đầy đủ.

## 4. Thu thập dữ liệu để giải nghĩa một mã đối tác

### 4.1. Bộ thông tin tối thiểu cho một sự kiện

BA cần xác nhận đối tác có cung cấp được những dữ kiện nào, giá trị nào bắt buộc và cách xử lý khi thiếu. Đây là hợp đồng ý nghĩa dữ liệu, không chỉ là danh sách trường kỹ thuật.

| Dữ kiện | Vai trò đối với quyết định nghiệp vụ |
|---|---|
| Đối tác, tài khoản dịch vụ, sản phẩm vận chuyển | Giới hạn phạm vi áp dụng và tránh nhầm giữa các hợp đồng |
| Mã sự kiện của đối tác | Nhận diện cùng một sự kiện được gửi lại |
| Mã vận đơn, mã kiện, cấp đối tượng | Xác định chính xác đối tượng chịu tác động |
| Mã trạng thái gốc và mã lý do | Phân biệt ý nghĩa chi tiết, không chỉ dựa trên nhãn hiển thị |
| Thời điểm xảy ra, múi giờ, thời điểm nội bộ nhận | Phân biệt hàng đi lúc nào với thông tin đến lúc nào |
| Điểm khai thác, nguồn quét, chủ thể bàn giao nếu có | Đánh giá bối cảnh vật lý và trách nhiệm giữ hàng |
| Mã lần giao | Không gộp hai lần giao thật thành một hoặc tạo thêm lần giao do gửi lại |
| Tham chiếu POD và kết quả kiểm tra POD | Đánh giá có đủ căn cứ ghi nhận giao thành công |
| Số tiền, loại tiền, loại nghiệp vụ COD, mã khoản thu | Phân biệt tiền phải thu, tiền đã thu và tiền được kê chuyển trả |
| Mã sự kiện bị sửa, lý do sửa và người phê duyệt nếu là đính chính | Bảo toàn lịch sử, tránh coi đính chính là diễn biến mới |

POD là bằng chứng giao hàng theo thỏa thuận dịch vụ, chẳng hạn xác nhận điện tử hoặc biên nhận của người nhận được phép. Chỉ có một đường dẫn hoặc tệp đính kèm không đồng nghĩa POD hợp lệ. Cần xác định bằng chứng thuộc đúng kiện hoặc phạm vi kiện, đúng lần giao và đáp ứng yêu cầu xác thực. Không thu thập thêm dữ liệu cá nhân ngoài nhu cầu xác minh đã được cho phép.

### 4.2. Các câu hỏi phải chốt với bộ phận vận hành và đối tác

- Mã phát sinh lúc nhân viên thao tác, khi hệ thống kiểm tra xong hay khi toàn bộ chuyến kết thúc?
- Mã áp dụng cho một kiện, mọi kiện trong vận đơn hay chỉ các kiện có trong danh sách đi kèm?
- Quét “đã nhận” là nhận vật lý hay chấp nhận dữ liệu đơn hàng?
- “Giao thất bại” kết thúc một lần giao hay đã có quyết định kết thúc dịch vụ?
- Mã giao thành công có thể xuất hiện trước khi POD được kiểm tra không?
- Một bảng kê COD thể hiện khoản đã thu, khoản dự kiến chuyển trả hay khoản đã chuyển trả?
- Khi mất mạng, thiết bị có giữ thời gian gốc và mã lần giao không? Đồng hồ lệch được nhận biết thế nào?
- Đối tác có thể sửa một sự kiện cũ không? Sửa bằng thông điệp mới hay thay nội dung cùng mã?
- Khi thiếu quét nhập kho nhưng có quét xuất kho, bộ phận nào xác minh khoảng trống bàn giao?

Đầu ra cần là quy tắc có người chịu trách nhiệm xác nhận. Không chỉ lưu một bảng chú giải mà không biết ai có quyền quyết định khi cách hiểu thay đổi.

## 5. Cấu trúc bảng ánh xạ có thể dùng để vận hành

### 5.1. Ánh xạ là tập điều kiện và hành động

Một dòng ánh xạ nên trả lời đầy đủ:

```text
Phạm vi áp dụng
+ mã trạng thái gốc, mã lý do, cấp đối tượng
+ điều kiện về trạng thái hiện tại và bằng chứng
→ ý nghĩa nghiệp vụ
→ dữ liệu được cập nhật
→ dữ liệu không được cập nhật
→ ngoại lệ, người xử lý và dấu vết cần lưu
```

Không viết một dòng chung kiểu `COMPLETE → DA_GIAO` nếu còn nhiều nghĩa chưa được phân biệt. Cùng mã có thể cần nhiều dòng theo sản phẩm dịch vụ, cấp đối tượng hoặc lý do. Các dòng phải loại trừ nhau hoặc có thứ tự ưu tiên rõ ràng; nếu hai dòng cùng khớp mà cho kết quả khác nhau, phải đưa vào xử lý xung đột thay vì chọn ngẫu nhiên.

### 5.2. Bảng ví dụ của đối tác giả lập Hạc Vận

Giả định hợp đồng dịch vụ `HV-TC` quy định mỗi kiện phải có xác nhận riêng. COD được phân bổ theo kiện trước khi bàn giao. Các mã dưới đây chỉ có ý nghĩa trong hợp đồng giả lập này.

| Mã và phạm vi đầu vào | Điều kiện bổ sung | Ý nghĩa và cập nhật được phép | Khi không đủ điều kiện |
|---|---|---|---|
| `DATA_ACCEPTED`, vận đơn | Vận đơn đối chiếu đúng tài khoản | Đối tác đã nhận dữ liệu; lưu xác nhận tích hợp, kiện vẫn `CHO_BAN_GIAO` | Giữ sự kiện để đối chiếu, không tạo kiện lạ |
| `PICKUP_OK`, kiện | Có mã kiện và xác nhận nhận bàn giao phù hợp | Kiện sang `DOI_TAC_DA_NHAN`; ghi bên nhận trách nhiệm | Chờ kiểm tra bàn giao, không coi việc đặt lịch lấy là đã lấy |
| `HUB_IN` hoặc `HUB_OUT`, kiện | Điểm khai thác hợp lệ, sự kiện phù hợp lịch sử | Cập nhật nhật ký quét; thể hiện `DANG_TRUNG_CHUYEN` nếu thuộc diễn biến hiện tại | Nếu là sự kiện cũ, chỉ bổ sung lịch sử; nếu mâu thuẫn, tạo việc xác minh |
| `LASTMILE_READY`, kiện | Kiện được ghi nhận tại điểm chặng cuối | Chuyển `CHO_GIAO` nếu luồng hiện tại cho phép | Không suy ra đã phân nhân viên giao |
| `OUT_FOR_DELIVERY`, kiện | Có lần giao và xác nhận xuất giao | Chuyển `DANG_GIAO`, gắn lần giao | Thiếu lần giao: giữ chờ bổ sung, không tự đếm một lần giao mới từ mỗi thông điệp |
| `ATTEMPT_FAIL`, kiện và lần giao | Lý do thuộc danh mục, lần giao khớp | Ghi kết quả không thành công; chuyển `CHO_XU_LY_GIAO_LAI` nếu đây là lần giao hiện hành | Không đổi sang đang hoàn chỉ từ lý do “không liên hệ được” |
| `DELIVERED`, kiện và lần giao | POD hợp lệ, người nhận đúng quyền, không có mâu thuẫn chưa xử lý | Chuyển kiện `DA_GIAO`, kết thúc kết quả giao của kiện trong lần giao | Lưu tuyên bố của đối tác, chờ POD hoặc xử lý mâu thuẫn; chưa xác nhận nội bộ đã giao |
| `DELIVERY_BATCH_DONE`, vận đơn | Có danh sách kết quả từng kiện | Áp dụng theo từng kiện đủ điều kiện, rồi tính kết quả vận đơn | Không có danh sách và hợp đồng không bảo đảm phạm vi: không giao đủ hàng loạt |
| `RETURN_MOVING`, kiện | Có quyết định hoàn hợp lệ và sự kiện thực hiện hoàn | Chuyển `DANG_HOAN` | Chỉ có yêu cầu hoàn: lưu yêu cầu, chưa xác nhận đang hoàn |
| `RETURNED`, kiện | Có xác nhận bàn giao cho bên nhận hoàn được phép | Chuyển `DA_HOAN` | Giữ chờ xác minh bàn giao hoàn |
| `COD_COLLECTED`, khoản thu | Có mã khoản thu, mã kiện, số tiền và loại tiền hợp lệ | Ghi nhận tiền thu, tính đủ/thiếu/thừa so với nghĩa vụ | Không đổi trạng thái giao nhận; khoản tiền chưa rõ đối tượng vào chờ đối soát |
| `COD_STATEMENT`, bảng kê | Các dòng kê liên kết được khoản thu và kỳ đối soát | Ghi nhận đã kê, tính tổng và chênh lệch | Không coi là đã chuyển trả khi chưa có chứng từ chuyển trả |
| Mã chưa biết | Không khớp phiên bản ánh xạ đang áp dụng | Lưu nguyên bản, gắn cờ chưa ánh xạ, chuyển người phụ trách | Không mặc định đổi thành “Đang vận chuyển” hoặc bỏ qua im lặng |

Một mã được chấp nhận ở mức tiếp nhận thông điệp không có nghĩa cập nhật nghiệp vụ đã được chấp nhận. Báo cáo tích hợp cần phân biệt “đã nhận”, “đã xử lý và áp dụng”, “đã nhận nhưng chờ bằng chứng” và “bị từ chối do sai phạm vi”. Nếu gộp tất cả thành thành công, đội vận hành không thấy các kiện vẫn chưa có kết luận.

### 5.3. Trường quản trị cho từng dòng ánh xạ

Ngoài nội dung trong bảng, hồ sơ ánh xạ cần có mã quy tắc, phiên bản, thời gian hiệu lực, phạm vi hợp đồng, người phê duyệt nghiệp vụ và bộ ca nghiệm thu. Khi áp dụng, mỗi sự kiện phải truy ngược được về dòng và phiên bản đã dùng.

Tên hiển thị do đối tác dịch hoặc đổi có thể thay đổi mà không đổi nghĩa. Ngược lại, cùng một mã nhưng thay ý nghĩa là thay đổi hợp đồng dữ liệu, cần đánh giá tác động. Không lấy chuỗi nhãn tiếng Việt hoặc tiếng Anh làm khóa duy nhất nếu đối tác có mã ổn định.

## 6. Xử lý theo sự kiện, không ghi đè mù quáng

### 6.1. Trình tự ra quyết định

Một sự kiện mới nên đi qua chuỗi kiểm tra nghiệp vụ sau:

1. **Xác định nguồn và phạm vi:** đúng đối tác, tài khoản, dịch vụ và quyền cập nhật lô hàng này không?
2. **Xác định đối tượng:** mã kiện, vận đơn và lần giao có liên kết hợp lệ không? Nếu không xác định được kiện thì chưa cập nhật kiện.
3. **Nhận diện sự kiện đã có:** đây là thông điệp gửi lại, một quét vật lý mới hay một đính chính?
4. **Chọn quy tắc có hiệu lực:** đủ mã lý do, cấp đối tượng và điều kiện đặc thù dịch vụ chưa?
5. **Đánh giá thời gian và bằng chứng:** sự kiện thuộc phần nào của lịch sử? POD hoặc bàn giao có đạt yêu cầu không?
6. **Kiểm tra chuyển trạng thái:** có phù hợp nhánh hiện hành, quyết định hoàn và trách nhiệm đang được xác nhận không?
7. **Áp dụng phần được phép:** cập nhật nhật ký, lần giao, tiến trình kiện hoặc khoản thu theo đúng phạm vi; không kéo theo các kết luận khác.
8. **Tính trạng thái tổng hợp và phát việc ngoại lệ:** tính lại đơn/vận đơn từ các kiện, ghi rõ phần thiếu bằng chứng và bên phải xử lý.

Đây là trình tự nghĩa vụ phân tích, không ràng buộc cách đội kỹ thuật triển khai bên trong. Điều cần nghiệm thu là kết quả và khả năng giải thích được quyết định.

### 6.2. Thời điểm xảy ra khác thời điểm nhận

Ví dụ, thiết bị ghi nhận quét tại kho lúc 08:10 nhưng đến 10:00 mới có mạng để gửi. Trong lúc đó, thông điệp xuất giao lúc 09:20 đã đến lúc 09:21. Nếu chỉ dùng thời điểm nhận, nội bộ có thể làm kiện từ “Đang giao” lùi về “Đang trung chuyển”.

Cần lưu cả hai thời điểm và nguồn thời gian:

- Thời điểm xảy ra dùng để đặt sự kiện vào hành trình khi đủ tin cậy.
- Thời điểm nhận dùng để đo độ trễ và giải thích vì sao màn hình được cập nhật muộn.
- Số thứ tự do đối tác cung cấp chỉ được dùng để xác định thứ tự trong đúng phạm vi đối tác cam kết; không mặc định so sánh được giữa mọi thiết bị.
- Nếu thời gian gốc thiếu, sai múi giờ hoặc lệch đồng hồ đáng kể, không tự coi đó là bằng chứng sự kiện mới nhất. Cần chính sách đánh dấu và người xử lý.

Không có một ngưỡng trễ đúng cho mọi mạng lưới. Kho, chặng trung chuyển và giao ở khu vực kết nối yếu có đặc điểm khác nhau. Ngưỡng cảnh báo phải được vận hành thống nhất theo dịch vụ, nhưng vượt ngưỡng không có nghĩa sự kiện vật lý tự động sai.

### 6.3. Quét trùng không đồng nghĩa mọi bản ghi giống nhau đều thừa

Phân biệt ba trường hợp:

| Trường hợp | Cách hiểu | Hành vi yêu cầu |
|---|---|---|
| Cùng mã sự kiện trong cùng phạm vi định danh, cùng nội dung | Gửi lại cùng sự kiện | Không phát sinh chuyển trạng thái, khoản thu hay lần giao lần thứ hai; lưu dấu lần nhận lại nếu cần |
| Cùng mã sự kiện nhưng khác số tiền, kiện hoặc kết quả | Xung đột dữ liệu hoặc cách gửi đính chính chưa đúng thỏa thuận | Giữ cả dấu vết, chặn ghi đè tự động, chuyển xử lý |
| Hai mã sự kiện khác nhau nhưng cùng mã trạng thái | Có thể là hai quét thật hoặc hai sự kiện tương đương | Giữ nhật ký; chỉ gộp tác động theo quy tắc đã thống nhất, không xóa theo mã trạng thái đơn thuần |

Một kiện có thể được quét `HUB_IN` nhiều lần qua nhiều trung tâm. Hai lần giao không thành công cũng có thể có cùng lý do. Nếu khử trùng theo “mã kiện + mã trạng thái”, hệ thống có thể làm mất lần bàn giao hoặc làm giảm sai số lần giao.

Với đối tác không có mã sự kiện ổn định, BA phải ghi rõ giới hạn của khóa thay thế và quy trình xử lý va chạm. Không dùng một khóa đoán từ vài trường rồi tuyên bố đã bảo đảm không trùng trong mọi trường hợp.

### 6.4. Đến muộn, trái thứ tự và trái sự thật là ba vấn đề khác nhau

- **Đến muộn nhưng phù hợp lịch sử:** quét nhập kho xảy ra trước xuất giao, tới sau. Bổ sung vào lịch sử, không hạ trạng thái hiện tại.
- **Đến muộn và bổ sung bằng chứng còn thiếu:** POD của sự kiện giao đã lưu tới sau. Xem lại sự kiện đang chờ theo đúng quy tắc, không tạo một lần giao thành công thứ hai.
- **Thời gian không đáng tin:** hai sự kiện có thứ tự không xác định. Gắn cờ, dùng các căn cứ được phép khác hoặc chờ xác minh; không suy diễn từ thời điểm nhận.
- **Mâu thuẫn vật lý hoặc trách nhiệm:** kiện đã có POD hợp lệ nhưng một nguồn khác báo đang giữ kiện để hoàn ở thời điểm sau. Không chọn sự kiện mới đến hoặc sự kiện có mã “cao hơn”. Giữ kết quả đã xác nhận, hiển thị mâu thuẫn và giao người có thẩm quyền xác minh.

Giữ kết quả đã xác nhận trong lúc xác minh không có nghĩa kết quả đó không thể sai. Nếu kết luận cần sửa, thực hiện đính chính có lý do, thẩm quyền, tham chiếu sự kiện gốc và lưu giá trị trước/sau. Không xóa dấu vết để làm lịch sử trông nhất quán.

## 7. Sản phẩm mẫu: hai kiện, giao một phần và lệch COD

### 7.1. Dữ kiện và chính sách của dịch vụ giả lập

Ngày 12/06/2026, đơn `DH-620` gồm hai kiện, cùng vận đơn `HV-620` của Hạc Vận:

| Kiện | Tiền COD phải thu đã được phân bổ | Điểm bàn giao ban đầu |
|---|---:|---|
| `K-620-A` | 650.000 VND | Kho K-A |
| `K-620-B` | 350.000 VND | Kho K-A |
| Tổng | 1.000.000 VND | Hai kiện độc lập |

Các giả định đã được phê duyệt cho riêng tình huống:

- Được giao từng kiện, không được mở kiện để giao bớt hàng bên trong. “Giao một phần” trong bài nghĩa là giao một số kiện của đơn hoặc vận đơn, không phải giao một phần nội dung trong một kiện.
- Giao đủ đơn nghĩa là cả hai kiện đều `DA_GIAO`. Một kiện đã giao, kiện kia chưa giao thì kết quả tổng hợp là “Đã giao một phần”, kèm tiến trình của kiện còn lại.
- Hợp đồng yêu cầu xác nhận giao riêng cho từng kiện và POD hợp lệ trước khi nội bộ xác nhận `DA_GIAO`.
- Một lần giao có thể bao gồm cả hai kiện nhưng kết quả phải ghi riêng theo kiện. Khóa kết quả giao gồm lần giao và kiện.
- Phải thu đủ COD được phân bổ khi giao kiện. Nếu thực tế thu thiếu mà hàng đã được bàn giao và POD hợp lệ, vẫn ghi đúng sự thật đã giao; tạo ngoại lệ vi phạm thu hộ, không sửa thành chưa giao để che chênh lệch.
- Tiền thu, tiền kê và tiền đã chuyển trả là ba dữ kiện riêng. Chưa có chứng từ chuyển trả thì chưa kết luận đã nhận tiền.
- Các thời điểm dưới đây đều là giờ Việt Nam, UTC+07:00. Các thời điểm trong cùng ngày trừ khi ghi khác.

### 7.2. Nhật ký nhận được

| Mã sự kiện | Xảy ra | Nhận lúc | Nội dung và bằng chứng |
|---|---|---|---|
| `E-01` | 07:00 | 07:01 | `DATA_ACCEPTED`, cấp vận đơn `HV-620` |
| `E-02A`, `E-02B` | 07:35 | 07:36 | `PICKUP_OK` cho từng kiện, biên bản bàn giao `BG-12` khớp hai kiện |
| `E-03B` | 09:05 | 14:10 | `HUB_IN` cho B tại trung tâm K-B; thiết bị mất mạng sau khi ghi quét |
| `E-04A`, `E-04B` | 10:15 | 10:16 | `OUT_FOR_DELIVERY`, hai kiện thuộc lần giao `LG-620-1`, có xác nhận xuất giao; hồ sơ điểm giao đủ điều kiện |
| `E-05A` | 11:20 | 11:21 | `DELIVERED` cho A, POD `POD-A1` hợp lệ, người nhận có quyền nhận |
| `E-06A` | 11:20 | 11:22 | `COD_COLLECTED` cho A, khoản `TH-A1` là 600.000 VND |
| `E-05A` gửi lại | 11:20 | 11:25 | Cùng mã và cùng nội dung với sự kiện giao A |
| `E-07B` | 11:25 | 11:27 | `ATTEMPT_FAIL` cho B trong `LG-620-1`, lý do không liên hệ được; chưa có quyết định hoàn |
| `E-08` | 11:30 | 11:31 | `DELIVERY_BATCH_DONE` cấp vận đơn, không có danh sách kết quả từng kiện |
| `E-09` | 17:00 | 17:05 | Bảng kê COD `BK-12` có dòng `TH-A1` là 600.000 VND, không có khoản B; chưa có chứng từ chuyển trả |

Việc tiếp nhận `E-04` dù thiếu một số quét trung gian phải tuân theo chính sách khoảng trống hành trình đã nêu: xác nhận xuất giao và hồ sơ điểm giao đủ căn cứ cho trạng thái hiện tại; phần quét còn thiếu được cảnh báo riêng. Không suy ra đã nhận đủ mọi dấu quét.

### 7.3. Yêu cầu tự phân tích

Trước khi xem phần tự đối chiếu, hãy trả lời:

1. Sau `E-01`, đối tác đã giữ hai kiện chưa?
2. Sau `E-05A`, trạng thái của A và kết quả tổng hợp đơn là gì? Cần thông tin gì để không báo giao đủ?
3. Bản gửi lại `E-05A` có tạo thêm một lần giao thành công không?
4. `E-07B` có đủ để đưa B sang `DANG_HOAN` không?
5. Khi `E-03B` đến lúc 14:10, nội bộ phải cập nhật phần nào và giữ nguyên phần nào?
6. `E-08` có được dùng để ghi giao thành công B không?
7. Đến 17:05, khoản thu hộ thiếu bao nhiêu, thuộc kiện nào, và đã có thể kết luận đối tác chuyển trả tiền chưa?

### 7.4. Tự đối chiếu và giải thích

<details>
<summary>Mở kết quả cho bảy câu hỏi của sản phẩm mẫu</summary>

**1. Sau tiếp nhận dữ liệu:** `E-01` chỉ xác nhận đối tác nhận thông tin vận đơn. Cả hai kiện vẫn `CHO_BAN_GIAO` cho đến khi có bằng chứng nhận bàn giao. `E-02A/B` mới xác nhận đối tác đã nhận trách nhiệm với từng kiện.

**2. Sau giao A:** A là `DA_GIAO` do có POD hợp lệ. Đơn và vận đơn chưa giao đủ vì B chưa có kết quả giao thành công. Sau khi biết kết quả B, đơn được trình bày “Đã giao một phần; B chờ xử lý giao lại”. Số lần giao phát sinh từ lần giao có thật, không từ số thông điệp nhận được.

**3. Quét gửi lại:** `E-05A` lần hai không đổi kết quả, không tăng số kiện đã giao và không phát sinh thêm doanh thu, cước hay khoản thu. Dấu nhận lại được lưu phục vụ kiểm tra tích hợp.

**4. B chưa được hoàn:** `E-07B` ghi thất bại một lần giao, B chuyển `CHO_XU_LY_GIAO_LAI`. Không có quyết định và hành động hoàn hợp lệ nên không chuyển sang `DANG_HOAN`. Hai kiện trong cùng lần giao có thể có kết quả khác nhau.

**5. Quét tới sau:** `E-03B` nằm trước xuất giao theo thời điểm xảy ra, phù hợp hành trình đã biết. Bổ sung quét tại K-B vào lịch sử và xử lý cảnh báo thiếu đoạn tương ứng; trạng thái hiện tại của B vẫn là `CHO_XU_LY_GIAO_LAI`. Không thay bên chịu trách nhiệm hiện tại chỉ vì thông điệp cũ tới sau.

**6. Hoàn tất lô không phải giao đủ:** `E-08` không có phạm vi từng kiện, trong khi hợp đồng yêu cầu kết quả riêng. Lưu sự kiện hoàn tất tác vụ vận đơn nhưng không dùng nó để ghi giao B. Trạng thái vận đơn do nội bộ tổng hợp từ kiện, không được mã cấp vận đơn này ghi đè.

**7. COD:**

- A phải thu 650.000 VND, thực thu 600.000 VND: thiếu **50.000 VND** cho A.
- B phải thu 350.000 VND nhưng chưa giao, chưa có khoản thu. Đây là nghĩa vụ còn chờ thực hiện khi giao tiếp, không phải khoản thu thiếu của một kiện đã giao.
- Tổng COD còn chưa thu so với cả đơn là 400.000 VND, gồm 50.000 VND chênh lệch A và 350.000 VND chưa đến kết quả giao của B. Hai khoản cần được trình bày tách biệt.
- `BK-12` kê 600.000 VND, khớp số thực thu được báo của A. Khớp bảng kê với khoản thu không làm biến mất 50.000 VND thiếu so với nghĩa vụ của A.
- Chưa có chứng từ chuyển trả nên trạng thái chuyển trả vẫn chưa được xác nhận. Không gọi 600.000 VND là số tiền người gửi đã nhận.

Đội giao nhận cần xử lý việc giao tiếp B; bộ phận thu hộ cần làm rõ chênh lệch A theo thẩm quyền. Không có lý do nghiệp vụ để giữ cả hai kiện ở “Đang giao” chỉ vì tiền chưa khớp, cũng không được đóng toàn bộ đơn là hoàn tất tài chính.

</details>

### 7.5. Phiếu kết quả vận hành hoàn chỉnh tại 17:05

Đây là đầu ra bàn giao cho điều phối và đối soát, không phải yêu cầu tạo thêm sự kiện vật lý. Mỗi kết luận phải dẫn được về quy tắc trong bảng ánh xạ và bằng chứng trong nhật ký:

| Đối tượng hoặc chỉ tiêu | Kết luận được phép | Căn cứ và phần việc còn mở |
|---|---|---|
| `K-620-A` | `DA_GIAO`; kết quả của A trong `LG-620-1` thành công | `E-05A`, `POD-A1`; giữ một tác động dù nhận sự kiện hai lần |
| `K-620-B` | `CHO_XU_LY_GIAO_LAI`; kết quả của B trong `LG-620-1` không thành công | `E-07B`; điều phối quyết định bước tiếp theo, chưa có căn cứ hoàn |
| `DH-620` và `HV-620` | Đã giao một phần: 1/2 kiện | Tổng hợp từ A và B; `E-08` không được ghi giao thay cho B |
| Lịch sử của B | Có quét tại K-B xảy ra 09:05, nhận 14:10 | `E-03B`; bổ sung lịch sử, không lùi trạng thái hiện tại hoặc tự đổi trách nhiệm |
| Thu hộ A | Phải thu 650.000; thực thu 600.000; thiếu 50.000 VND | `TH-A1`; bộ phận thu hộ xử lý chênh lệch, không phủ nhận POD |
| Thu hộ B | Nghĩa vụ 350.000 VND còn chờ thực hiện khi giao tiếp | Chưa có khoản thu cho B; không gộp thành khoản thu thiếu của A |
| Kê và chuyển trả | Đã kê 600.000 VND; chưa xác nhận chuyển trả | `BK-12` khớp khoản thu nhưng chưa có chứng từ chuyển trả |

Ba quyết định thiết kế làm cho phiếu này dùng được khi vận hành:

1. **Tổng hợp từ kết quả từng kiện:** giữ mẫu số hai kiện đã chốt để không đóng nhầm toàn đơn khi chỉ giao A; mã hoàn tất cấp vận đơn thiếu phạm vi là nhánh ngoại lệ, không phải bằng chứng giao B.
2. **Tách lịch sử và tác động hiện tại:** lưu cả hai thời điểm cùng dấu nhận lại; quét ngoại tuyến được bổ sung đúng chỗ mà không tạo lần giao mới hay đổi người giữ hàng từ thông tin cũ.
3. **Tách giao nhận và các lớp COD:** so nghĩa vụ với khoản thu để thấy thiếu 50.000 VND, so bảng kê với khoản thu để thấy đã kê khớp, rồi chỉ xác nhận chuyển trả khi có chứng từ riêng. Nhờ vậy, một lớp khớp không che sai lệch ở lớp khác.

## 8. Những biến thể phải đưa vào yêu cầu

### 8.1. Đối tác gửi “đã giao” trước POD

Giữ sự kiện đối tác tuyên bố đã giao và thời gian gốc, đánh dấu chờ bằng chứng. Với chính sách trong ví dụ, chưa chuyển nội bộ sang `DA_GIAO`. Trạng thái hiển thị phải cho người dùng biết có tuyên bố mới đang chờ xác minh, không chỉ hiện trạng thái cũ như không có thông tin gì.

Khi POD tới, đối chiếu đúng kiện, lần giao và sự kiện đang chờ. Nếu đạt, áp dụng kết quả một lần; lưu cả thời điểm giao thực tế và thời điểm nội bộ đủ căn cứ xác nhận. Nếu không đạt, giao người có trách nhiệm kiểm tra; không dùng ảnh hoặc biên nhận của kiện khác để bù cho đủ.

### 8.2. Mất kết nối kéo dài

Không suy ra kiện bị mất, giao thất bại hoặc đã hoàn chỉ vì không nhận cập nhật. Giữ tiến trình cuối đã xác nhận, thể hiện dữ liệu chậm và lần kết nối gần nhất nếu có. Ngưỡng tạo công việc truy tìm hoặc liên hệ đối tác phải dựa trên cam kết dịch vụ, chặng đường và dấu quét cuối.

Khi kết nối trở lại, tiếp nhận chuỗi sự kiện theo ý nghĩa và thời gian gốc đã kiểm tra. Không gửi thông báo lặp “đang giao” rồi “đã giao” nhiều lần cho cùng kết quả chỉ vì xử lý lại các thông điệp cũ. Chính sách thông báo cần nêu khi nào chỉ cập nhật lịch sử và khi nào có thay đổi có ý nghĩa cần báo.

### 8.3. Một vận đơn được chia kiện sau khi tạo

Nếu mô hình cho phép bổ sung hoặc tách kiện, cần quản lý quan hệ có hiệu lực và lịch sử thay đổi đã được phép. Không dùng danh sách kiện hiện tại để diễn giải ngược một sự kiện cấp vận đơn ở thời điểm danh sách còn khác.

Đặc biệt, không tự phân bổ đều COD giữa các kiện. Nghĩa vụ thu hộ khi giao từng kiện phải theo chính sách đã được người có quyền duyệt. Thiếu phân bổ thì chưa thể kết luận giao một phần đã thu đúng, dù tổng COD của vận đơn đã biết.

### 8.4. Có yêu cầu hoàn sau giao thành công

Yêu cầu trả hàng từ khách sau khi đã nhận không tự phủ định sự kiện giao ban đầu. Cần quy trình hoàn sau giao hoặc yêu cầu trả hàng có liên kết, phân biệt với hoàn do giao không thành công. Nếu tổ chức dùng cùng mạng vận chuyển cho cả hai, vẫn phải giữ rõ lần bàn giao đi và lần bàn giao hoàn.

Không cho mã `RETURNED` của luồng hoàn ghi đè mất POD của luồng giao. Việc tổng hợp kết quả thương mại của đơn hàng có thể đổi theo chính sách đổi trả, nhưng lịch sử vận chuyển phải phản ánh đủ hai hành trình có thật.

### 8.5. Đối tác đính chính một số tiền

Nếu khoản `TH-A1` được điều chỉnh từ 600.000 lên 650.000 VND, phải xác định đây là sửa báo cáo do nhập sai hay một lần thu bổ sung thực tế. Sửa báo cáo cần dấu đính chính và chứng từ phù hợp; thu bổ sung cần một khoản thu có liên kết. Hai trường hợp có tác động khác nhau đến nhật ký và đối soát.

Không cộng một bản sửa vào khoản cũ như một lần thu mới, cũng không ghi đè số cũ mà không lưu lý do. Sau xử lý đúng, mới tính lại trạng thái thiếu/đủ COD và ảnh hưởng tới bảng kê liên quan.

## 9. Tổng hợp trạng thái đơn và vận đơn từ các kiện

Đối với chính sách giả lập trong bài, có thể đặc tả các quy tắc đọc như sau:

| Tình hình các kiện phải giao | Kết quả giao nhận tổng hợp |
|---|---|
| Chưa kiện nào giao thành công, còn kiện đang thực hiện | Chưa giao thành công; hiển thị tiến trình chi tiết |
| Có ít nhất một kiện đã giao, còn kiện chưa giao | Đã giao một phần; nêu số kiện đã giao và tình trạng phần còn lại |
| Tất cả kiện phải giao đều đã giao và đáp ứng bằng chứng | Đã giao đủ |
| Tất cả kiện đều đã hoàn theo quy trình | Đã hoàn toàn bộ |
| Có kiện đã giao, có kiện đã hoàn | Kết quả hỗn hợp: giao một phần, hoàn phần còn lại |
| Còn kiện chưa xác định hoặc có mâu thuẫn chưa giải quyết | Nêu rõ phần chưa xác nhận; không báo hoàn tất đủ |

Tập “kiện phải giao” phải được xác định từ phạm vi dịch vụ hợp lệ. Nếu hủy một kiện trước khi nhận hàng hoặc điều chỉnh phạm vi, cần có quyết định được phép và dấu lịch sử. Không tự loại kiện chưa giao khỏi mẫu số để làm tỷ lệ giao đủ tăng lên.

Kết quả tổng hợp là dữ liệu tính từ trạng thái chi tiết, không phải nơi che các ngoại lệ. Một đơn “Đã giao đủ” vẫn có thể kèm “COD chưa chuyển trả” hoặc “Có chênh lệch thu hộ”. Nếu cần khái niệm “đã đóng hồ sơ dịch vụ”, phải định nghĩa thêm điều kiện tài chính và khiếu nại, không dùng thay cho sự thật đã giao hàng.

## 10. Phiên bản ánh xạ, ngoại lệ và khả năng truy vết

### 10.1. Khi đối tác thay đổi cách dùng mã

Giả sử từ một thời điểm được thỏa thuận, `DONE` của Hạc Vận được chuyển từ “kết thúc chuyến” sang “kết thúc xử lý vận đơn”. Đây không phải thay một nhãn giao diện. Cần:

1. Ghi định nghĩa cũ và mới, phạm vi dịch vụ, ngày giờ hiệu lực và nguồn xác nhận được phép.
2. Xác định dùng thời điểm xảy ra hay thời điểm nhận để chọn phiên bản. Ưu tiên thời điểm nghiệp vụ nếu đáng tin và phù hợp hợp đồng; trường hợp không đủ thời gian phải có quy tắc riêng, không đoán.
3. Kiểm tra các sự kiện tới muộn vắt qua mốc hiệu lực và các sự kiện đang chờ bằng chứng.
4. Thử trên bộ ca giao đủ, giao một phần, giao lại, hoàn và COD trước khi bật quy tắc.
5. Không tự diễn giải lại toàn bộ lịch sử theo nghĩa mới. Nếu cần tính lại dữ liệu cũ, phải có phạm vi, người duyệt, báo cáo tác động và dấu lần xử lý lại.

Khi xử lý lại, không tạo thêm khoản thu hoặc phát lại thông báo khách hàng nếu kết quả nghiệp vụ không đổi. Nếu cách hiểu cũ từng dẫn tới kết luận sai, việc sửa phải có kế hoạch xử lý các quyết định đã dựa vào nó, chẳng hạn một hồ sơ chăm sóc khách hàng đã đóng.

### 10.2. Nhật ký quyết định cần trả lời được gì?

Với một kiện bị khiếu nại, người vận hành cần truy được:

- Đối tác đã gửi nội dung gì, phạm vi nào và vào hai thời điểm xảy ra/nhận nào?
- Sự kiện nào thực sự đổi kết quả; sự kiện nào chỉ bổ sung lịch sử hoặc bị giữ lại?
- Phiên bản và dòng ánh xạ nào được áp dụng?
- POD, biên bản bàn giao hoặc khoản thu nào là căn cứ?
- Có xung đột hoặc đính chính không, ai phê duyệt và thay đổi điều gì?
- Đơn và vận đơn đã được tổng hợp từ những kiện nào ở thời điểm ra quyết định?

Không cần cho mọi vai trò xem toàn bộ bằng chứng cá nhân. Quyền xem, thời gian lưu và khả năng tải bằng chứng phải theo chính sách được phép. Nhân viên chỉ cần trạng thái xác minh không nhất thiết cần xem nội dung POD gốc.

### 10.3. Ngoại lệ phải có nơi tiếp nhận

| Ngoại lệ | Đầu mối xử lý minh họa | Điều kiện đóng việc |
|---|---|---|
| Mã mới, chưa có nghĩa được thống nhất | Phụ trách tích hợp cùng vận hành đối tác | Có quyết định nghĩa, quy tắc và kiểm tra áp dụng các sự kiện đang chờ |
| Không xác định được kiện hoặc vận đơn | Điều phối dữ liệu vận chuyển | Xác nhận được quan hệ đúng hoặc từ chối có lý do |
| Thiếu hoặc sai POD | Đội giao nhận và bộ phận xác minh bằng chứng | Có bằng chứng hợp lệ hoặc kết luận không công nhận kết quả giao |
| Quét xung đột với trách nhiệm giữ hàng | Quản lý khai thác và các bên bàn giao | Có kết luận bàn giao và sửa dữ liệu có kiểm soát nếu cần |
| Thu thiếu hoặc kê lệch COD | Bộ phận đối soát thu hộ | Xác định nguyên nhân, trách nhiệm và chứng từ điều chỉnh/thu bổ sung theo quy định |

Thời hạn và quyền quyết định do doanh nghiệp xác lập theo dịch vụ; bài học không đặt một con số chung. Tuy nhiên, mọi nhóm ngoại lệ đều cần hạn xử lý, cơ chế chuyển cấp và cách thông báo cho người đang dùng trạng thái đó.

## 11. Tiêu chí nghiệm thu theo tình huống vận hành

Bộ nghiệm thu không chỉ kiểm tra mã đầu vào đổi ra đúng chữ. Cần kiểm tra cả những gì **không được đổi**, số lần tác động và bằng chứng giải thích kết quả.

| Mã ca | Cho trước và sự kiện | Kết quả cần quan sát |
|---|---|---|
| `AC-01` | Hai kiện chờ bàn giao; nhận `DATA_ACCEPTED` cấp vận đơn | Ghi đối tác nhận dữ liệu; không đổi thành đối tác đã giữ kiện; không lập bàn giao vật lý |
| `AC-02` | A đang giao, POD hợp lệ cho đúng A và đúng lần giao | A `DA_GIAO`; lần giao của A có kết quả thành công; B không thay đổi |
| `AC-03` | Giống AC-02 nhưng thiếu POD theo chính sách bài | Lưu tuyên bố giao, gắn việc chờ bằng chứng; chưa xác nhận `DA_GIAO`; không báo giao đủ cho khách |
| `AC-04` | Gửi lại cùng mã `E-05A`, cùng nội dung | Chỉ một tác động giao thành công; không tăng số lần giao hoặc số kiện đã giao; dấu gửi lại truy được |
| `AC-05` | Cùng mã khoản thu nhưng số tiền khác, không có cơ chế đính chính hợp lệ | Không cộng hai lần và không ghi đè mù; hiện xung đột, giữ dấu dữ liệu để đối soát |
| `AC-06` | Hai lần giao thật có mã khác nhau, cùng lý do không thành công | Hai kết quả lần giao riêng; không khử trùng chỉ vì cùng mã trạng thái; tiến trình kiện theo lần hiện hành |
| `AC-07` | B đã chờ xử lý giao lại; quét nhập kho cũ tới sau do mất mạng | Nhật ký có quét đúng thời điểm gốc; trạng thái hiện tại và trách nhiệm hiện hành không lùi theo sự kiện cũ |
| `AC-08` | A đã giao, B giao không thành công; có mã hoàn tất vận đơn thiếu kết quả từng kiện | Đơn vẫn giao một phần; không biến B thành đã giao; cảnh báo thiếu phạm vi nếu cần |
| `AC-09` | Lần giao B không thành công nhưng chưa có quyết định và thực hiện hoàn | Không chuyển `DANG_HOAN` hoặc `DA_HOAN`; có việc xử lý tiếp theo |
| `AC-10` | A phải thu 650.000, đã thu 600.000, POD hợp lệ | A vẫn `DA_GIAO`; COD thiếu 50.000; có ngoại lệ thu hộ; không sửa sự thật giao hàng |
| `AC-11` | Bảng kê có 600.000 khớp khoản thu A, chưa có chứng từ chuyển trả | Đã kê 600.000; chênh 50.000 nghĩa vụ A vẫn tồn tại; chưa xác nhận chuyển trả |
| `AC-12` | Mã không nằm trong từ điển hoặc sự kiện ngoài tài khoản được phép | Không đổi trạng thái kiện; phân biệt chưa ánh xạ với sai phạm vi; có dấu lý do và nơi xử lý |
| `AC-13` | Có bằng chứng giao hợp lệ nhưng thiếu một quét trung gian, không có mâu thuẫn | Áp dụng đúng chính sách đã duyệt: có thể xác nhận giao và giữ cảnh báo thiếu đoạn; không sinh quét giả |
| `AC-14` | Sau POD hợp lệ xuất hiện sự kiện nói kiện còn ở luồng hoàn, không khớp lịch sử | Không tự chọn nguồn đến sau; mở xử lý mâu thuẫn, lưu căn cứ và trách nhiệm quyết định |
| `AC-15` | Sự kiện xảy ra trước mốc đổi ánh xạ nhưng tới sau mốc | Chọn đúng phiên bản theo quy tắc hiệu lực; lưu phiên bản đã áp dụng; không diễn giải bằng nghĩa mới tùy tiện |
| `AC-16` | Đồng hồ thiết bị không đáng tin, không có thứ tự đáng tin thay thế | Không lấy thời điểm nhận làm chứng cứ chắc chắn; hiện bất định và xử lý theo chính sách đã duyệt |

Khi chạy nghiệm thu, đối chiếu đồng thời nhật ký quét, kết quả từng lần giao, màn hình kiện, tổng hợp đơn/vận đơn và số liệu COD. Một màn hình đúng nhưng bảng kê bị cộng trùng vẫn là lỗi nghiệp vụ. Một sự kiện được lưu nhưng không ai biết đang chờ POD cũng chưa đạt yêu cầu vận hành.

## Lỗi thường gặp và cách sửa

| Cách làm dễ sai | Hậu quả thực tế | Cách thay thế |
|---|---|---|
| Ánh xạ theo từ khóa “success”, “done”, “complete” | Đóng nhầm đơn còn kiện chưa giao | Chốt nghĩa theo cấp đối tượng, sự kiện kích hoạt và bằng chứng |
| Dùng một cột “Trạng thái” cho giao hàng lẫn COD | Giao rồi nhưng bị hiện chưa giao; hoặc tiền chưa về nhưng hiện hoàn tất | Tách giao nhận, bằng chứng, khoản thu và chuyển trả |
| Lấy trạng thái mới nhận nhất | Quét ngoại tuyến kéo kiện lùi về kho | Lưu hai thời điểm, kiểm tra thứ tự và diễn biến hợp lệ |
| Áp dụng một mã vận đơn cho tất cả kiện | Báo giao đủ khi mới giao một phần | Yêu cầu phạm vi kiện và tính tổng hợp từ chi tiết |
| Dùng cùng mã trạng thái để khử trùng | Mất lần giao và lần quét thật | Dùng định danh sự kiện và quy tắc tác động có phạm vi rõ |
| Không nhận ra cùng mã sự kiện đổi nội dung | Ghi đè POD hoặc số tiền không có dấu vết | Nhận diện xung đột, đính chính có thẩm quyền |
| Mã chưa biết thì cho về “Đang vận chuyển” | Che thay đổi quy trình, chậm phát hiện hàng đã hoàn hoặc giao thất bại | Giữ trạng thái đã xác nhận, nêu cảnh báo và xử lý mã mới |
| Có bảng kê là coi đã nhận tiền | Đối soát báo đúng giả tạo, khó truy nợ | Phân biệt phải thu, thực thu, đã kê, đã chuyển trả và đã đối soát |
| Tự thêm sự kiện trung gian để đủ luồng | Lịch sử bàn giao không còn phản ánh thực tế | Ghi khoảng trống thông tin, không tạo bằng chứng chưa có |

## Bài thực hành

Bốn bài dưới đây là bốn ca giả lập độc lập, không cộng dồn dữ kiện với nhau hoặc với `DH-620`. Mỗi ca dùng chính sách phải có POD hợp lệ theo từng kiện trước khi xác nhận đã giao; các sự kiện đều thuộc đúng tài khoản dịch vụ trừ khi đề nói khác.

### Bài 1. Xác định cấp và giới hạn chứng minh

**Đầu vào:** Vận đơn `VD-810` có hai kiện `K-810-1`, `K-810-2`, đều `CHO_BAN_GIAO`. Nhận `S-810` mang mã `DATA_ACCEPTED` cấp vận đơn, không có biên bản nhận hàng. Sau đó nhận `S-811` mang mã `PICKUP_OK` cho riêng `K-810-1`, có xác nhận nhận vật lý hợp lệ; không có sự kiện của kiện còn lại.

**Đầu ra yêu cầu:** Lập hai dòng ánh xạ, mỗi dòng gồm sự kiện, đối tượng, điều kiện, cập nhật được phép và điều không được suy ra. Chốt trạng thái hai kiện và viết một câu kết quả tổng hợp không khiến người đọc tưởng đối tác đã nhận đủ hai kiện.

### Bài 2. Gửi lại trong lúc POD còn thiếu

**Đầu vào:** `K-820` đang giao trong lần `LG-820-1`, không COD. Đối tác gửi `S-820` mang mã `DELIVERED` ba lần, cùng nội dung và cùng mã trong phạm vi định danh đã chốt; cả ba lần đều chưa kèm POD. Sau đó POD `P-820` được xác minh hợp lệ, gắn đúng `S-820`, `K-820` và `LG-820-1`. Không có xung đột khác.

**Đầu ra yêu cầu:** Mô tả kết quả trước và sau khi POD hợp lệ, số tác động giao thành công, số lần giao thật và dấu vết cần giữ. Viết hai tiêu chí Given–When–Then, một cho gửi lại thiếu POD và một cho bổ sung POD.

### Bài 3. Ngoại tuyến và lần giao lại

**Đầu vào:** Trong cùng ngày, giờ UTC+07:00 đáng tin cậy, `K-830` có `S-831` xuất giao lần `LG-830-1` lúc 08:00, nhận 08:01; `S-832` thất bại lần đó lúc 09:00, nhận 09:01; `S-833` xuất giao lại có xác nhận lần `LG-830-2` lúc 13:00, nhận 13:01. Đến 14:00, thiết bị hết mất mạng và gửi `S-830` quét nhập điểm chặng cuối lúc 07:30. Lúc 14:02 đối tác gửi lại `S-832`, cùng nội dung. Chưa có kết quả của `LG-830-2`, chưa có quyết định hoàn. Các sự kiện không mâu thuẫn vật lý.

**Đầu ra yêu cầu:** Lập thứ tự lịch sử theo thời điểm xảy ra, chỉ rõ trạng thái hiện tại và kết quả của mỗi lần giao. Phân loại hai thông điệp nhận lúc 14:00, 14:02; nêu phần được bổ sung, phần phải giữ nguyên và một tiêu chí nghiệm thu chống lùi trạng thái.

### Bài 4. Thiết kế phiếu giao một phần và đối soát

**Đầu vào:** Đơn `DH-840`, vận đơn `VD-840`, gồm `K-840-A` phải thu 420.000 VND và `K-840-B` phải thu 280.000 VND; được giao riêng từng kiện. A đã có POD hợp lệ và khoản thu duy nhất `TH-840-A` là 400.000 VND. B giao không thành công, chưa thu và chưa có quyết định hoàn. Đối tác gửi `DELIVERY_BATCH_DONE` cấp vận đơn không có danh sách kiện. Bảng kê `BK-840` kê `TH-840-A` là 390.000 VND; chưa có chứng từ chuyển trả. Nhật ký khoản thu A chưa có đính chính được duyệt.

**Đầu ra yêu cầu:** Lập phiếu gồm kết quả từng kiện, kết quả đơn/vận đơn, chênh nghĩa vụ–thực thu, chênh thực thu–bảng kê, phần nghĩa vụ B còn chờ và trạng thái chuyển trả. Không cộng hai chênh lệch khác bản chất thành tiền mất. Viết ba tiêu chí Given–When–Then cho mã hoàn tất cấp vận đơn, lệch bảng kê và thiếu chứng từ chuyển trả; chỉ định đầu mối xử lý.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1:**

| Sự kiện | Đối tượng và điều kiện | Cập nhật được phép | Không được suy ra |
|---|---|---|---|
| `S-810` | `VD-810`, đúng tài khoản, chưa có xác nhận vật lý | Lưu đối tác đã nhận dữ liệu vận đơn | Không đổi hai kiện thành đối tác đã giữ hàng |
| `S-811` | `K-810-1`, nhận vật lý được xác nhận | Kiện 1 sang `DOI_TAC_DA_NHAN`, ghi trách nhiệm nhận bàn giao | Không cập nhật kiện 2 chỉ vì cùng vận đơn |

`K-810-2` vẫn `CHO_BAN_GIAO`. Câu tổng hợp phù hợp: “Đối tác đã xác nhận nhận vật lý 1/2 kiện; kiện 2 còn chờ bàn giao”. Chưa có kiện giao thành công. Phải tách xác nhận dữ liệu với nhận hàng vì hai sự kiện chứng minh hai việc khác nhau.

**Bài 2:** Trước POD, lưu tuyên bố đã giao cùng cờ chờ bằng chứng, giữ tiến trình xác nhận trước đó là `DANG_GIAO`; không tạo ba kết quả giao. Sau khi `P-820` hợp lệ, xem lại chính sự kiện đang chờ, đổi kiện sang `DA_GIAO` một lần, kết thúc kết quả của kiện trong `LG-820-1`. Có một lần giao thật và một tác động giao thành công, vì gửi lại không phải lần thực hiện mới. Giữ bản gốc, dấu nhận lại, trạng thái kiểm tra POD, hai thời điểm giao/xác nhận và quy tắc áp dụng.

- **Given** `S-820` đã nhận nhưng thiếu POD, **When** cùng sự kiện tới lại với nội dung không đổi, **Then** vẫn chờ bằng chứng, số tác động giao thành công bằng 0 và không thêm lần giao.
- **Given** `S-820` đang chờ, **When** POD đúng kiện và đúng lần giao được xác minh hợp lệ, **Then** xác nhận `DA_GIAO` một lần, hết chờ POD và vẫn chỉ có `LG-820-1`.

**Bài 3:** Thứ tự nghiệp vụ là `S-830` 07:30 → `S-831` 08:00 → `S-832` 09:00 → `S-833` 13:00. Hiện tại kiện `DANG_GIAO` trong `LG-830-2`; lần 1 không thành công, lần 2 đang thực hiện chưa có kết quả. Thông điệp 14:00 là sự kiện đến muộn phù hợp lịch sử: bổ sung quét chặng cuối và xử lý cảnh báo thiếu đoạn tương ứng. Thông điệp 14:02 là gửi lại: chỉ lưu dấu nhận lại. Không kết thúc lần 2 hay chuyển hoàn vì sự kiện thất bại thuộc lần 1, không phải diễn biến mới.

**Given** lần 2 đã xuất giao hợp lệ, **When** quét nhập điểm 07:30 tới muộn rồi thất bại lần 1 được gửi lại, **Then** lịch sử có quét gốc, kiện vẫn `DANG_GIAO` trong lần 2, chỉ có hai lần giao và không phát sinh quyết định hoàn.

**Bài 4:**

| Chỉ tiêu | Kết quả và giải thích |
|---|---|
| A | `DA_GIAO` do POD hợp lệ; COD thiếu 420.000 − 400.000 = **20.000 VND** so với nghĩa vụ A |
| B | `CHO_XU_LY_GIAO_LAI`; 280.000 VND là nghĩa vụ còn chờ, không phải khoản đã thu thiếu của A |
| Đơn/vận đơn | Đã giao một phần, 1/2 kiện; mã cấp vận đơn thiếu phạm vi không chứng minh B đã giao |
| Bảng kê | Kê 390.000 so với thực thu ghi nhận 400.000: **lệch thiếu kê 10.000 VND**, cần kiểm tra, chưa được giảm khoản thu A |
| Chuyển trả | Chưa được xác nhận; bảng kê không thay chứng từ chuyển trả |

Tổng nghĩa vụ còn chưa thu so với cả đơn là 300.000 VND, gồm 20.000 thiếu của A và 280.000 chờ ở B. Chênh bảng kê 10.000 VND là vấn đề khác lớp, không cộng thành 310.000 VND tiền chưa thu hoặc kết luận 30.000 VND tiền mất. Bộ phận thu hộ/đối soát xác minh hai chênh lệch riêng; điều phối xử lý B.

- **Given** chỉ A có kết quả giao hợp lệ, **When** nhận mã hoàn tất cấp vận đơn thiếu danh sách kiện, **Then** đơn vẫn giao một phần, B không đổi và sự kiện thiếu phạm vi được chuyển đầu mối tích hợp/vận hành xác minh.
- **Given** khoản thu A 400.000 chưa có đính chính, **When** bảng kê chỉ có 390.000, **Then** hiện chênh kê 10.000, giữ khoản thu 400.000 và mở việc đối soát, không tự ghi giảm để ép khớp.
- **Given** chưa có chứng từ chuyển trả, **When** bảng kê được tiếp nhận, **Then** chỉ cập nhật đã kê 390.000, không xác nhận đã chuyển trả hay đóng ngoại lệ thiếu COD của A.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một mã có nhãn “hoàn tất” chưa đủ để xác nhận cả vận đơn đã giao?
2. Trạng thái vận hành đã xác nhận và cờ chất lượng dữ liệu khác nhau thế nào?
3. Cùng mã trạng thái nhưng khác mã sự kiện có luôn là quét trùng không? Vì sao?
4. Vì sao dùng thời điểm nhận để chọn phiên bản ánh xạ có thể sai khi quy tắc đổi giữa hai lần gửi?
5. POD hợp lệ và bảng kê khớp khoản thu đã đủ kết luận dịch vụ đóng tài chính chưa?
6. Mất kết nối có chứng minh kiện giao thất bại không, và màn hình cần cho người vận hành thấy gì?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Nhãn có thể mô tả kết thúc tác vụ, chuyến, lần giao hoặc một phần kiện. Cần xác định cấp đối tượng, phạm vi kiện và bằng chứng theo hợp đồng; chỉ kết quả từng kiện đủ điều kiện mới làm căn cứ tổng hợp giao đủ.
2. Trạng thái vận hành nói sự thật đã có căn cứ, như đang giao; cờ chất lượng nói giới hạn của dữ liệu, như thiếu POD hoặc có mâu thuẫn. Giữ đồng thời hai trục giúp không xóa sự thật đã biết và cũng không che việc cần xác minh.
3. Không. Hai quét ở hai trung tâm hoặc hai lần giao thật có thể cùng mã trạng thái. Cần định danh sự kiện trong phạm vi đã thống nhất, mã lần giao và bối cảnh trước khi quyết định gộp tác động.
4. Sự kiện xảy ra trước mốc nhưng tới sau có thể mang nghĩa cũ. Chọn phiên bản theo quy tắc hiệu lực đã duyệt và thời gian nghiệp vụ đáng tin; nếu thời gian không đủ tin cậy thì xử lý bất định thay vì tự chọn nghĩa mới.
5. Chưa. POD chứng minh giao hàng, bảng kê khớp khoản thu chỉ chứng minh hai lớp ghi nhận đó khớp nhau; còn phải kiểm tra nghĩa vụ thu đủ, chứng từ chuyển trả và các điều kiện đóng tài chính được phép khác. Không suy ra tiền người gửi đã nhận từ một bảng kê.
6. Không; thiếu cập nhật chỉ chứng minh thông tin đang chậm hoặc gián đoạn. Hiển thị tiến trình cuối đã xác nhận, thời điểm cập nhật/kết nối biết được, cảnh báo chậm dữ liệu và việc xử lý theo ngưỡng dịch vụ đã thống nhất để người vận hành biết mức độ chắc chắn.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng ánh xạ ghi đối tác, tài khoản, dịch vụ, cấp đối tượng và điều kiện áp dụng; sự kiện ngoài phạm vi không cập nhật kiện.
- [ ] Tách xác nhận dữ liệu khỏi nhận vật lý; `DATA_ACCEPTED` không sinh bàn giao hoặc đổi bên giữ hàng.
- [ ] Giao một phần được tổng hợp từ danh sách kiện có hiệu lực; ca một kiện giao, một kiện chưa giao không thành giao đủ.
- [ ] Ca thiếu POD giữ được tuyên bố đối tác và công việc chờ; ca bổ sung POD đúng kiện chỉ xác nhận kết quả một lần.
- [ ] Gửi lại cùng sự kiện không tăng lần giao, số kiện đã giao, khoản thu hoặc thông báo có cùng ý nghĩa.
- [ ] Quét ngoại tuyến có thời điểm gốc đáng tin được chèn vào lịch sử mà không lùi trạng thái và trách nhiệm hiện hành.
- [ ] Thất bại của lần giao cũ không kết thúc lần giao mới; không chuyển hoàn khi thiếu quyết định và bằng chứng thực hiện hoàn.
- [ ] Cùng mã sự kiện đổi tiền hoặc đổi kiện được nhận diện là xung đột/đính chính, không ghi đè hoặc cộng thêm không kiểm soát.
- [ ] Đối chiếu riêng nghĩa vụ–thực thu, thực thu–bảng kê và bảng kê–chứng từ chuyển trả; mỗi chênh lệch có đối tượng và đầu mối xử lý.
- [ ] Mã lạ, thời gian không tin cậy và mất kết nối hiện cảnh báo cùng người xử lý, không tự tạo trạng thái hoặc dấu quét để lấp khoảng trống.
- [ ] Ca tới muộn qua mốc hiệu lực dùng đúng phiên bản; quyết định truy được sự kiện gốc, quy tắc, bằng chứng và người duyệt đính chính.
- [ ] Quyền xem POD và thời gian lưu bằng chứng được xác định theo vai trò; người chỉ cần kết quả xác minh không mặc định xem dữ liệu cá nhân gốc.

## 12. Điểm cần mang vào đặc tả tích hợp

Một đặc tả ánh xạ dùng được cho kho và giao nhận cần làm rõ sáu điều:

1. **Đúng đối tượng:** đơn, kiện, vận đơn, lần giao và khoản thu có quan hệ rõ, không dùng thay nhau.
2. **Đúng ý nghĩa:** mã đối tác được giải thích theo hợp đồng dịch vụ và điều kiện vận hành, không dịch từ nhãn.
3. **Đúng căn cứ:** quét mã, biên bản bàn giao, POD và bảng kê chỉ chứng minh phần thuộc phạm vi của chúng.
4. **Đúng thời gian và số lần tác động:** dữ liệu đến muộn vẫn vào lịch sử đúng chỗ; gửi lại không tạo thêm lần giao hoặc tiền thu.
5. **Đúng phần việc còn mở:** giao một phần, thiếu POD và lệch COD phải hiện thành công việc có người chịu trách nhiệm, không bị che bởi trạng thái tổng hợp.
6. **Giải thích được quyết định:** mỗi thay đổi truy được về sự kiện gốc, phiên bản ánh xạ, bằng chứng và người duyệt đính chính nếu có.

Mục tiêu cuối cùng không phải làm các hệ thống hiển thị cùng một chữ. Mục tiêu là để kho biết còn giữ kiện nào, điều phối biết ai đang chịu trách nhiệm, giao nhận biết cần làm gì tiếp và bộ phận thu hộ biết tiền nào đã thu, tiền nào còn thiếu, tiền nào chưa được chuyển trả.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra khái niệm trao đổi sự kiện và ý nghĩa trạng thái; không tự quyết định mã riêng, điều kiện POD hay chính sách COD của Hạc Vận. Các liên kết dẫn về cổng chính thức để tra đúng tên tài liệu, không giả định đường dẫn phiên bản cụ thể.

1. [GS1 — EPCIS Standard, bản 2.0](https://www.gs1.org/)
   Tra mô hình sự kiện về đối tượng, thời gian, địa điểm và bối cảnh nghiệp vụ; đối chiếu cách giữ bằng chứng quan sát thay vì chỉ một nhãn trạng thái hiện tại.
2. [GS1 — Core Business Vocabulary Standard, bản 2.0](https://www.gs1.org/)
   Tra ý nghĩa các bước nghiệp vụ và tình trạng đối tượng khi trao đổi sự kiện; dùng để phân biệt hoạt động đã diễn ra với tình trạng được suy ra, không coi là bảng ánh xạ bắt buộc cho mã đối tác.
3. [UNECE — UN/EDIFACT, thông điệp IFTSTA: International multimodal status report message](https://unece.org/)
   Tra cấu trúc thông báo trạng thái vận tải, các bên và tham chiếu liên quan để rà soát phạm vi lô/kiện, mã trạng thái và lý do trước khi lập quy tắc nội bộ.
