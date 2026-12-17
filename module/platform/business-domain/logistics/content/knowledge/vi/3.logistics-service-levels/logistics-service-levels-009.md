# Quản lý phiên bản chính sách theo khách hàng, tuyến và đối tác

> **Trọng tâm bài học:** Chọn và lưu đúng bộ chính sách theo khách, chiều tuyến, đối tác và mốc quyết định để giải thích được điều kiện của từng phần hàng. **Nguyên tắc cốt lõi:** Giữ riêng cam kết đã chấp thuận, năng lực thực hiện hiện tại và sự việc có bằng chứng; phát hành bản mới không được xóa lịch sử bàn giao, cấp lại lượt giao hoặc sửa số tiền đã thực thu.

## Mục tiêu học tập

- Phân biệt phiên bản bất biến, khoảng hiệu lực, thời điểm công bố và bộ căn cứ đã áp dụng cho một quyết định logistics.
- Xác định đúng khách dịch vụ, chiều tuyến, phạm vi kiện và vai trò đối tác trước khi chọn quy tắc hoặc ngoại lệ.
- Thiết kế hồ sơ quyết định giữ được cam kết gốc đồng thời kiểm tương thích với năng lực hiện tại của bên thực hiện.
- Xử lý đổi đối tác, POD trùng hoặc đến muộn mà không làm tăng số lần giao, nhân đôi COD hay làm lùi trạng thái có bằng chứng.
- Lập phương án sửa lựa chọn nhầm chính sách và tiêu chí nghiệm thu bảo toàn dấu vết, phần hàng còn mở cùng trách nhiệm thu/nộp tiền.

## Bối cảnh và phạm vi

Một vận đơn được tiếp nhận theo thỏa thuận hôm qua có thể đang được giao bởi đối tác vừa đổi điều kiện nhận việc hôm nay. Nếu hệ thống chỉ tra “chính sách mới nhất”, cùng một bằng chứng giao hàng có thể cho kết quả khác sau mỗi lần cập nhật cấu hình. Người vận hành không giải thích được vì sao kiện bị từ chối, vì sao số lần giao còn lại giảm hoặc vì sao tiền thu hộ thay đổi.

Quản lý phiên bản trong logistics phải nối được **điều khoản đã chấp thuận, điều kiện thực hiện từng công đoạn và bằng chứng thực tế**. Bài học dùng các chính sách, mã, ngày giờ và số tiền giả định để phân tích yêu cầu nghiệp vụ. Đây không phải điều khoản của một hãng cụ thể hay kết luận pháp lý về quyền đơn phương thay đổi hợp đồng.

## 1. Xác định chính sách đang điều khiển điều gì

Không nên gom mọi điều kiện vào một tài liệu duy nhất rồi gắn tài liệu đó lên toàn bộ đơn hàng. Một bộ dịch vụ có thể chứa nhiều nhóm quy tắc, khác nhau cả về chủ thể ban hành lẫn thời điểm áp dụng.

| Nhóm chính sách | Ví dụ câu hỏi nghiệp vụ | Đối tượng cần xét | Mốc lựa chọn phải được quy định |
| --- | --- | --- | --- |
| Tiếp nhận dịch vụ | Khách này được gửi loại hàng nào trên tuyến nào? | Yêu cầu/vận đơn, khách ký dịch vụ, tuyến và sản phẩm | Khi quyết định nhận dịch vụ theo thỏa thuận |
| Cam kết đã chấp thuận | Được giao tách không, hạn nào, số lần giao tối đa nào? | Phạm vi vận đơn hoặc từng kiện được cam kết | Mốc ràng buộc cam kết của dịch vụ |
| Năng lực đối tác | Đối tác có nhận chặng, thu COD, nhận điểm hẹn không? | Chặng/nhiệm vụ, địa bàn, loại kiện và vai trò đối tác | Khi phân công và trước thao tác cần kiểm lại |
| Thực hiện giao | Ai được nhận thay, cần loại POD nào? | Lần giao và kiện trong phạm vi lần đó | Theo điều kiện đã chốt và yêu cầu vận hành có hiệu lực |
| Hoàn hàng | Ai duyệt hoàn, điểm nhận hoàn là đâu? | Yêu cầu hoàn và phần kiện được phép hoàn | Khi quyết định, với nghĩa vụ đã có được giữ rõ |
| Thu và nộp COD | Thu cho phần hàng nào, ai nộp, thuộc kỳ nào? | Khoản phải thu, giao dịch thu và bảng kê nộp | Từng loại quyết định; không lấy một ngày thay cho tất cả |

**Chính sách cam kết** và **khả năng thực hiện hiện tại** phải được đối chiếu, không thay thế nhau. Nếu đã hứa giao hai kiện theo từng phần nhưng đối tác mới không hỗ trợ giao tách, hệ thống phải phát hiện phương án không tương thích. Nó không được tự biến thỏa thuận của khách thành “giao tất cả hoặc không giao”.

Tên “khách hàng” cũng cần rõ. Khách ký hợp đồng dịch vụ, người gửi thực tế, sàn tạo đơn và người hưởng COD có thể khác nhau. Ngoại lệ dành cho tài khoản ký dịch vụ không được tự áp cho mọi tổ chức có cùng tên hiển thị hoặc cùng người nhận hàng.

## 2. Phân biệt bản chính sách, hiệu lực và căn cứ đã áp dụng

### 2.1. Năm lớp thông tin cần giữ riêng

| Lớp | Nội dung tối thiểu | Lỗi nếu chỉ lưu một mã chung |
| --- | --- | --- |
| Họ chính sách | Ví dụ `DICH_VU_NOI_DIA`, `NANG_LUC_CHANG_CUOI` | Không biết phiên bản đang thuộc nhóm quyết định nào |
| Phiên bản bất biến | Mã phiên bản, nội dung quy tắc, người phê duyệt, lý do thay đổi | Đọc lại mã cũ nhưng thấy nội dung mới |
| Phạm vi và hiệu lực | Khách, sản phẩm, tuyến, đối tác/vai trò, khoảng thời gian, mốc xét | Chọn đúng tài liệu nhưng sai khách, sai chặng hoặc sai thời điểm |
| Căn cứ đã áp dụng | Bộ phiên bản được chốt cho một quyết định và các đầu vào đã dùng | Không tái dựng được vì sao yêu cầu được chấp nhận |
| Kết quả thực hiện | Ai làm gì, kiện nào, POD nào, tiền nào; thời điểm phát sinh/ghi nhận | Nhầm thay đổi cấu hình với thay đổi sự việc đã xảy ra |

Một lần sửa câu chữ không đổi hành vi có thể được quản lý như một bản đính chính tài liệu, nhưng vẫn phải truy được bản đã phát hành. Một thay đổi từ “hai lần giao” thành “một lần giao” là thay đổi nghiệp vụ. Không sửa đè nội dung của phiên bản đang được các vận đơn tham chiếu.

Mã `v12` không tự chứng minh mới hơn hoặc đúng hơn `KH-A-03`. Thứ tự tăng phiên bản chỉ có ý nghĩa trong cùng họ chính sách. Chọn chính sách cần căn cứ phạm vi, hiệu lực, phê duyệt và quy tắc ưu tiên, không so số lớn nhất giữa các họ.

### 2.2. Hiệu lực không đồng nghĩa ngày đưa lên hệ thống

Một bản có thể được phê duyệt ngày 25, công bố ngày 27 và bắt đầu áp dụng ngày 1 tháng sau. Hệ thống cũng có thể nhập bản đó trễ. Cần lưu rõ:

- **Thời điểm phê duyệt:** khi người có thẩm quyền chấp thuận nội dung.
- **Thời điểm công bố/tiếp nhận:** khi cấu hình sẵn sàng trong môi trường vận hành.
- **Khoảng có hiệu lực nghiệp vụ:** khoảng thời gian mà quy tắc được phép chi phối đối tượng đã nêu.
- **Mốc xét hiệu lực:** thời điểm của loại quyết định, chẳng hạn chấp thuận vận đơn hay phân công chặng.
- **Thời điểm quyết định được ghi nhận:** khi hệ thống lập bản ghi lựa chọn và kết quả.

Ví dụ quy ước khoảng hiệu lực là **từ thời điểm bắt đầu, không bao gồm thời điểm kết thúc**. Bản cũ kết thúc `01/04/2027 00:00 +07:00`; bản mới bắt đầu đúng mốc đó. Quyết định chấp thuận lúc `31/03 23:59:59 +07:00` thuộc khoảng cũ; đúng `01/04 00:00:00 +07:00` thuộc khoảng mới. Quy ước này chỉ có tác dụng khi hai bản cùng phạm vi và cùng loại mốc xét.

Không dùng ngày ở thiết bị và ngày ở máy chủ như hai lựa chọn tùy tiện. Với tuyến qua nhiều múi giờ hoặc nhận dữ liệu trễ, phải quy định múi giờ và căn cứ thời điểm; dữ liệu thiếu hoặc đồng hồ đáng ngờ cần xác minh. Việc một thiết bị khai báo thời gian cũ chưa đủ để hưởng điều kiện cũ.

## 3. Chọn theo khách, tuyến và đối tác mà không ghép nhầm điều kiện

### 3.1. Khai báo phạm vi đủ để phân biệt các giao dịch

Một quy tắc giao nhận thường cần tổ hợp nhiều yếu tố:

| Yếu tố | Cách mô tả có thể kiểm chứng | Cách mô tả dễ gây nhầm |
| --- | --- | --- |
| Khách dịch vụ | Mã tài khoản và bên ký, phạm vi hợp đồng/chi nhánh | Tên cửa hàng gần giống nhau |
| Sản phẩm | Giao tiêu chuẩn nội địa, có COD, kiểu bàn giao | “Giao hàng” cho mọi sản phẩm |
| Tuyến | Điểm đi/đến và chiều tuyến, bộ vùng có phiên bản | Chỉ tên tỉnh, không rõ chiều hay điểm chuyển tiếp |
| Loại hàng/kiện | Điều kiện kích thước, loại xử lý đã chấp thuận | Chỉ khối lượng tổng vận đơn |
| Đối tác | Bên thực hiện và vai trò: lấy, chặng trục, giao, thu hộ | Một trường đối tác chung trên đầu đơn |
| Thời gian | Khoảng hiệu lực, múi giờ và mốc quyết định | Ngày tạo bản ghi bất kỳ |
| Ngoại lệ | Điều khoản nào được phép thay và ai duyệt | Ô “ghi chú VIP” không có phạm vi |

Tuyến HN → DN và DN → HN không mặc nhiên có cùng điều kiện. Một vận đơn nhiều chặng có thể có cùng cam kết với khách nhưng các đối tác khác nhau cho từng chặng. Khi đổi đối tác giao cuối, không được gán năng lực đối tác đó cho cả khâu lấy hàng trước đây.

Nếu phạm vi tuyến dựa trên bộ vùng, cần giữ phiên bản bộ vùng dùng khi quyết định. Địa chỉ không đổi nhưng ranh giới vùng phục vụ thay đổi vẫn có thể dẫn đến kết quả khác. Không chỉ lưu nhãn “trong vùng” mà bỏ mất căn cứ xác định.

### 3.2. Quy tắc ưu tiên phải được chấp thuận trước

Có thể thiết kế thứ tự giả định: điều khoản riêng của đúng khách và đúng sản phẩm được ưu tiên cho những trường được phép thay; phần không được thay vẫn theo nền dịch vụ. Tuy nhiên, **cụ thể hơn không mặc nhiên có quyền cao hơn**.

Ví dụ phụ lục khách cho phép giao tách không tự ghi đè một điều kiện cấm nhận hàng của tuyến hoặc biến một đối tác không có dịch vụ COD thành có COD. Cần xác định từng trường thuộc loại nào:

- **Điều khoản được phép tùy biến:** hạn dịch vụ, số lần giao, phương án nhận tại điểm, khi thỏa thuận đã xác định quyền thay đổi.
- **Điều kiện tương thích:** tuyến có phục vụ, đối tác có thực hiện loại công việc, giới hạn vận hành đã được phê duyệt. Không thể vượt qua chỉ bằng nhãn ưu tiên.
- **Điều kiện cần xác minh:** thiếu địa chỉ, chưa rõ bên hưởng COD, hai bản ngoại lệ chồng nhau. Giữ quyết định ở trạng thái chờ, không tự chọn bản thuận tiện nhất.

| Kết quả tìm quy tắc | Hành vi được quy định trong bài |
| --- | --- |
| Một bộ hợp lệ, đủ mọi điều kiện | Cho phép lập quyết định và lưu căn cứ |
| Không có bản riêng của khách | Chỉ dùng bản nền nếu hợp đồng và quy tắc dự phòng cho phép |
| Hai bản cùng ưu tiên, chồng phạm vi và hiệu lực | Chặn lựa chọn tự động, giao chủ thể xử lý xung đột |
| Có bản riêng nhưng quá hạn | Không dùng bản hết hạn; đánh giá bản kế tiếp hoặc dự phòng đã được cho phép |
| Cam kết khách hợp lệ nhưng năng lực đối tác không tương thích | Giữ cam kết; tìm phương án thực hiện hoặc xử lý thay đổi có phê duyệt |
| Không đủ dữ kiện xác định tuyến/khách/mốc xét | Chờ xác minh, nêu rõ dữ kiện còn thiếu |

Quy tắc dự phòng phải chỉ ra khi nào được dùng, ai chấp thuận và có cần báo khách không. “Không tìm thấy thì lấy bản mới nhất” không phải cơ chế dự phòng an toàn.

### 3.3. Chốt một bộ tương thích, không nhặt mỗi nơi một giá trị

Giả sử nền dịch vụ mới giảm số lần giao và tăng thời gian lưu; phụ lục khách cũ được soạn dựa trên nền trước. Nếu chỉ lấy “giá trị ưu tiên cao nhất” từng ô, có thể tạo ra tổ hợp chưa ai từng duyệt: số lần giao của bản mới, thời gian lưu của bản cũ và điều kiện hoàn từ một tuyến khác.

Sản phẩm phân tích nên có **bộ phiên bản tương thích**: nền nào, ngoại lệ nào, tuyến/vùng nào và các điều kiện phụ thuộc nào được phép kết hợp. Khi phát hành ngoại lệ mới, cần kiểm xem nó dùng với phiên bản nền nào, thay trường nào, giữ trường nào và xử lý vận đơn đang chạy ra sao.

Việc lưu bản chụp các giá trị đã áp dụng giúp giải thích quyết định. Bản chụp không được trở thành một nơi sửa tay làm mất quan hệ với tài liệu đã duyệt. Hồ sơ cần cả mã nguồn phiên bản, giá trị kết quả và dấu vết của lần lựa chọn.

## 4. Chốt ở đúng cấp đơn, kiện, vận đơn và lần giao

Một đơn hàng có thể tạo nhiều vận đơn ở các ngày khác nhau. Một vận đơn có nhiều kiện, giao qua nhiều lần và có thể đổi người thực hiện giữa chừng. Vì vậy, không có một trường `policyVersion` trên đầu đơn đủ thay thế mọi quan hệ.

| Cấp nghiệp vụ | Cần giữ gì? | Không được suy diễn |
| --- | --- | --- |
| Đơn hàng | Yêu cầu thương mại, phần hàng và những chấp thuận liên quan | Tất cả vận đơn tương lai luôn dùng bản ngày tạo đơn |
| Vận đơn | Cam kết được chấp thuận cho phạm vi vận chuyển, bộ căn cứ và hạn gốc | Tạo nhãn mới là tạo thêm nghĩa vụ hàng/COD |
| Kiện | Phần hàng, COD phân bổ, phạm vi điều khoản hoặc sửa đổi riêng nếu có | Một kiện đổi phương án làm mọi kiện khác đổi theo |
| Chặng/nhiệm vụ | Đối tác, vai trò, khả năng tương thích và căn cứ tại phân công | Đối tác mới tự thay điều khoản khách đã chấp thuận |
| Lần giao | Phiên thực hiện, các kiện được giao, điều kiện kiểm tra và kết quả | Mỗi bản tin kết quả tương ứng một lần giao mới |
| Khoản thu/bảng kê | Căn cứ phải thu, thực thu, người thu, người nộp, kỳ đối soát | Phiên bản hiện tại sửa được số tiền đã nhận ngoài thực tế |

**Chốt không có nghĩa là bỏ qua thay đổi ngoài thực tế.** Cam kết cũ được bảo toàn để đánh giá nghĩa vụ; điều kiện vận hành hiện tại vẫn phải được kiểm trước khi giao việc. Nếu một tuyến tạm ngừng hoặc đối tác không còn thực hiện công việc, cần tạo ngoại lệ có người xử lý và phương án bảo quản/bàn giao hàng, thay vì tiếp tục cho đi chỉ vì phiên bản cũ còn được tham chiếu.

Luồng lựa chọn có thể được biểu diễn như sau:

```mermaid
flowchart TD
    A["Xác định quyết định và phạm vi kiện"] --> B["Lấy khách, sản phẩm, tuyến và mốc xét"]
    B --> C["Tìm bộ phiên bản đã duyệt và có hiệu lực"]
    C --> D{"Có đúng một bộ hợp lệ?"}
    D -->|Không| E["Chờ xác minh hoặc xử lý xung đột"]
    D -->|Có| F["Đối chiếu cam kết đã chốt với năng lực hiện tại"]
    F --> G{"Tương thích để thực hiện?"}
    G -->|Không| H["Giữ nghĩa vụ, lập phương án có người duyệt"]
    G -->|Có| I["Ghi quyết định và bộ căn cứ áp dụng"]
    H --> F
    I --> J["Thực hiện, lưu quét mã, POD và khoản thu"]
    J --> K["Đánh giá đúng phạm vi và mốc chốt dữ liệu"]
    E --> B
```

## 5. Thay đổi giữa hành trình: sửa tương lai, không viết lại sự việc

### 5.1. Phân biệt bốn loại thay đổi

| Loại | Cách xử lý nghiệp vụ | Dữ liệu cần bảo toàn |
| --- | --- | --- |
| Phát hành bản mới cho giao dịch mới | Đổi điều kiện lựa chọn từ mốc đã công bố | Bản cũ và mọi quyết định đã sử dụng |
| Sửa đổi đã được chấp thuận cho phần hàng đang chạy | Tạo hồ sơ sửa đổi, phạm vi, hiệu lực và bên chấp thuận | Cam kết gốc, lý do, nội dung trước/sau và phần không đổi |
| Sửa một quyết định chọn nhầm chính sách | Xác minh sai sót, lập lần đánh giá lại và xử lý hậu quả | Kết quả sai ban đầu cùng căn cứ sửa; không ngụy tạo việc đã xảy ra |
| Sửa dữ kiện sự kiện như POD gắn nhầm kiện | Theo quy trình đính chính bằng chứng và xác minh | Bản gốc, bản đính chính, quan hệ thay thế và người duyệt |

Đổi phiên bản không thay thế quy trình đính chính POD. Sửa POD cũng không tự cho phép đổi điều khoản dịch vụ. Hai việc có thể liên quan nhưng phải có căn cứ riêng.

Với một sửa đổi thật sự, cần trả lời tối thiểu: ai đề nghị, ai có quyền chấp thuận, áp cho kiện nào, công việc nào chưa thực hiện, bắt đầu từ mốc nào, thay hạn hay chỉ thay dự kiến, ảnh hưởng COD/phí ra sao. Không gắn cờ “khách đồng ý” cho toàn đơn khi chỉ có cuộc gọi xác nhận đổi điểm nhận của một kiện.

### 5.2. Quét trùng, dữ liệu đến muộn và thiết bị mất mạng

Một sự kiện xảy ra trước khi bản mới có hiệu lực nhưng được gửi lên sau không tự chuyển sang điều kiện mới chỉ vì ngày ghi nhận muộn. Đồng thời, không tin mọi thời gian do thiết bị gửi như bằng chứng đủ mạnh để áp điều kiện cũ. Cần đối chiếu định danh nhiệm vụ, thời điểm đã phân công, POD, nhật ký thiết bị và quy tắc xác minh.

Hồ sơ có thể cần hai góc nhìn:

- **Điều đã xảy ra và được xác minh:** kết quả theo thời điểm nghiệp vụ và căn cứ đủ tin cậy.
- **Điều hệ thống biết ở một mốc chốt:** dữ kiện nào đã đến, phần nào còn chờ xác minh và kết luận lúc đó dựa trên gì.

Ví dụ báo cáo lúc 16:00 chưa nhận POD, nên để “chưa đủ bằng chứng kết luận”. POD đến 16:20 chứng minh giao lúc 15:05 thì có thể lập lần đánh giá bổ sung. Không sửa nhật ký báo cáo cũ để giả vờ lúc 16:00 đã biết dữ kiện tương lai.

Trong ví dụ thiết kế của bài, thiết bị mất mạng chỉ được thực hiện nhiệm vụ đã được giao và nằm trong phạm vi được phép khi offline. Bản lưu tạm có mã phiên bản, hạn sử dụng và phạm vi rõ ràng. Nếu một thao tác bắt buộc kiểm điều kiện mới trước khi thực hiện mà không có kết nối, chuyển sang phương án chờ/liên hệ điều hành đã định; không mặc nhiên dùng cấu hình cũ vô hạn.

Gửi lại cùng định danh sự kiện phải giữ tính duy nhất của kết quả. Một lần nâng phiên bản không làm bản quét cũ biến thành sự kiện mới; không phát sinh thêm lần giao, POD hay khoản thu COD chỉ vì bản tin được đánh giá lại.

### 5.3. Thu hồi và quay lại phương án cũ

Nếu bản mới lỗi, việc ngừng dùng nó cho quyết định tương lai cần phạm vi và mốc rõ. Có thể phát hành bản sửa hoặc chấp thuận lại bộ điều kiện trước với khoảng hiệu lực mới. Không xóa bản lỗi khỏi lịch sử nếu đã có vận đơn sử dụng.

Danh sách ảnh hưởng phải phân biệt: mới báo giá/chưa nhận; đã chấp thuận/chưa lấy; đang giữ hàng; đang giao; đã giao/chưa nộp COD; đã hoàn hoặc đã đối soát. Mỗi nhóm có hành động khác nhau. Với các khoản tiền đã phát sinh, sửa công thức phải thu có thể dẫn tới một khoản điều chỉnh được duyệt, không cho phép đổi số thực thu trên chứng từ gốc.

## 6. Ví dụ hoàn chỉnh: đổi chính sách khi hai kiện đang giao

### 6.1. Bộ chính sách và giả định

Dịch vụ học tập sử dụng múi giờ `+07:00`. Các ngày dưới đây chỉ là lịch mô phỏng, không dùng lịch nghỉ hay điều khoản thật của doanh nghiệp. Mốc ràng buộc cam kết với khách là **thời điểm chấp thuận dịch vụ cho vận đơn**; kiểm năng lực đối tác thực hiện khi phân công nhiệm vụ mới.

| Hồ sơ | Phạm vi và hiệu lực giả định | Nội dung liên quan |
| --- | --- | --- |
| `DV-12` | Giao tiêu chuẩn, chấp thuận trước `01/04/2027 00:00` | Cho phép hai lần giao; giao tách theo kiện nếu phần hàng và COD đã được phê duyệt |
| `DV-13` | Giao tiêu chuẩn, chấp thuận từ đúng mốc trên | Chỉ một lần giao theo cấu hình mới; không tự áp cho vận đơn đã chốt `DV-12` |
| `KH-A-03` | Đúng tài khoản `KH-A`, tuyến HN → DN, tương thích `DV-12` | Cho phép giao từng kiện và thu đúng phần COD được nhận; không sửa điều kiện năng lực đối tác |
| `TUYEN-06` | Bộ tuyến/vùng dùng khi chấp thuận `VD-901` | Phạm vi địa chỉ hợp lệ; ví dụ đã chốt hạn giao `03/04/2027 18:00` cho cả hai kiện |
| `B-CAP-02` | Đối tác B giao cuối; nhiệm vụ mới trước `02/04/2027 16:00` | Có giao tách và thu COD trên tuyến này |
| `B-CAP-03` | Đối tác B; nhiệm vụ mới từ `02/04/2027 16:00` | Không nhận nhiệm vụ COD mới trên tuyến; nhiệm vụ đã giao được rà soát riêng, không tự xóa kết quả |
| `C-CAP-05` | Đối tác C, có hiệu lực tại lần phân công thay | Có thể thực hiện phần kiện và COD còn lại theo cam kết cũ |

Đơn `DH-901` có vận đơn `VD-901`, hai kiện: `K-901-A` có COD phân bổ **400.000 đồng**, `K-901-B` có COD phân bổ **600.000 đồng**. Tổng là **1.000.000 đồng**. Phí vận chuyển do chủ hàng trả riêng, không có quyền tự khấu trừ vào COD. Trong tình huống, giới hạn hai lần được đếm theo từng kiện có kết quả thực hiện; một lần đi có thể chứa nhiều chi tiết kiện, còn bản tin gửi lại không phải lần thực hiện mới. Dịch vụ không cho tự mở kiện lấy một phần sản phẩm. Việc tiếp nhận kiện thực tế xảy ra sau mốc chấp thuận, nhưng không làm đổi mốc ràng buộc theo giả định đã nêu.

### 6.2. Nhật ký và các quyết định cần ghi

| Mốc | Sự việc và bằng chứng | Căn cứ được áp dụng | Kết quả đúng |
| --- | --- | --- | --- |
| `31/03 23:50` | Chấp thuận `VD-901`, đủ dữ kiện khách/tuyến/phần COD | `DV-12 + KH-A-03 + TUYEN-06` | Chốt bộ căn cứ, hai kiện, hạn gốc và quyền giao tách |
| `01/04 08:00` | Điểm lấy xác nhận nhận đủ A/B theo bảng kê | Hồ sơ cam kết đã chốt; điều kiện nhận giữ phù hợp | Có hai kiện thực nhận; không tự đổi sang `DV-13` |
| `02/04 09:00` | Phân công B nhiệm vụ `NV-B-01`, phạm vi A/B | Cam kết cũ đối chiếu `B-CAP-02` | B nhận nhiệm vụ hỗ trợ giao tách/COD; cần bằng chứng nhận giữ tương ứng |
| `02/04 09:10` | B xác nhận thực nhận A/B theo bảng kê `BG-B-01` | Đúng phạm vi nhiệm vụ và quy tắc chấp nhận bàn giao | B là bên giữ được xác nhận của hai kiện; không suy nhận giữ chỉ từ phân công |
| `02/04 15:05` | B giao A trong `LG-01`, POD hợp lệ, thu 400.000; mất mạng | Điều kiện của `LG-01` và phạm vi A | A đã giao ngoài thực tế; khoản thu mang mã `THU-A-01` |
| `02/04 15:30` | B thực hiện kiện `K-901-B` trong cùng lần đi `LG-01`, người nhận vắng; không thu | Cùng căn cứ nhưng kết quả từng kiện riêng | B chưa giao, có một lần không thành công; chưa thu 600.000 |
| `02/04 16:00` | `B-CAP-03` bắt đầu áp cho nhiệm vụ mới | Năng lực hiện tại của B | Không giao thêm nhiệm vụ COD mới cho B; không xóa nhiệm vụ cũ hay POD đã có |
| `02/04 16:20` | Nhận sự kiện giao A và bản gửi lại cùng mã | Xác minh thời điểm/POD, chống trùng | Ghi một kết quả giao và một khoản thu 400.000; không chọn `DV-13` |
| `02/04 16:25` | Bản cấp phát cũ của A đến muộn | Lịch sử sự kiện và quan hệ nhiệm vụ | Bổ sung lịch sử, không kéo A về “đang giao” |
| `02/04 16:30` | Điều hành muốn lập lần giao tiếp cho B | Cam kết `DV-12`; B hiện không nhận nhiệm vụ COD mới | Chặn phân công không tương thích, tạo phương án C và theo dõi B vẫn đang giữ kiện |
| `02/04 17:00` | Quỹ xác nhận B nộp 390.000 cho `THU-A-01` | Khoản thu 400.000 và bảng kê nộp | Mở chênh lệch 10.000; chưa hoàn tất đối soát, không sửa số khách đã trả |
| `03/04 09:00` | B bàn giao kiện B cho C, C xác nhận; lập `LG-02` | Cam kết cũ và `C-CAP-05` được kiểm tương thích | Đổi bên giữ có bằng chứng; lần giao tiếp còn trong quyền hai lần |
| `03/04 14:00` | C giao B có POD, thu 600.000 và sau đó nộp đủ theo bảng kê | `LG-02`, kiện B, khoản thu riêng | Hai kiện giao trước hạn; tổng thực thu 1.000.000, đã nộp 990.000, còn lệch 10.000 |

Các điều kiện thực hiện của ví dụ phải được ghi thành một bộ rõ ràng trước khi dùng để nghiệm thu. Thời điểm 16:00 không được diễn giải thành kết luận “B hết mọi quyền đối với hàng đang giữ”. Hệ thống cần biết nhiệm vụ nào đã tồn tại, ai còn giữ từng kiện và phương án nào đã được chấp thuận.

### 6.3. Sản phẩm đầu ra: hồ sơ căn cứ và bảng kết quả

Một hồ sơ quyết định chấp thuận đủ dùng có thể trình bày như sau:

| Trường nghiệp vụ | Giá trị của tình huống |
| --- | --- |
| Quyết định | `QD-CHAPNHAN-901`, chấp thuận `31/03/2027 23:50 +07:00` |
| Phạm vi | Vận đơn `VD-901`, kiện A/B, khách dịch vụ `KH-A` |
| Tuyến được xác định | HN → DN theo bộ vùng/tuyến `TUYEN-06` |
| Bộ tương thích | `DV-12 + KH-A-03 + TUYEN-06` |
| Điều kiện đã chốt | Hai lần giao; giao tách theo kiện; thu theo COD đã phân bổ |
| Hạn gốc | `03/04/2027 18:00 +07:00`, phạm vi hai kiện |
| Nguồn chấp thuận | Hồ sơ yêu cầu dịch vụ và xác nhận của bên có quyền trong tình huống |
| Quyết định phụ thuộc | Phân công B, bàn giao B → C, phân công C; mỗi quyết định có căn cứ riêng |
| Điều chưa được suy ra | Đổi đối tác không đổi phí, không tự sửa hạn hoặc cho khấu trừ COD |

Tại mốc `02/04 16:30`, bảng điều hành cần thể hiện A đã giao sau khi xác minh POD, B chưa giao và đang chờ phương án giao tiếp. Chưa được ghi cả vận đơn giao xong hay tổng 1.000.000 đồng đã thu. Tại mốc sau bảng kê cuối cùng, có thể kết luận hàng đã giao đủ nhưng **đối soát tiền vẫn còn mở 10.000 đồng**.

### 6.4. Vì sao chọn thiết kế này?

1. **Tách mốc ràng buộc khỏi ngày nhận hàng:** `VD-901` không mất điều kiện đã chấp thuận chỉ vì hàng được lấy sau giờ chuyển phiên bản. Nếu doanh nghiệp chọn mốc ràng buộc khác, phải mô tả khác từ đầu, không đổi cách tính khi gặp vụ việc khó.
2. **Tách cam kết khỏi năng lực đối tác:** B không nhận nhiệm vụ COD mới là một trở ngại thực hiện. Giữ cam kết cũ giúp xác định nghĩa vụ còn phải giải quyết, còn kiểm năng lực mới ngăn điều hành tiếp tục phân công một phương án không làm được.
3. **Bám phạm vi kiện và lần giao:** A thành công không đóng B; một bản gửi lại không tăng số lần. Bàn giao B → C chỉ đổi người thực hiện và bên giữ phần hàng liên quan.
4. **Giữ dấu vết thời gian và tiền:** POD xác minh được thời điểm giao trước mốc thay năng lực. Nộp thiếu tiền không biến thành giao thiếu hoặc giảm khoản thực thu.

**Nhánh ngoại lệ độc lập:** nếu khách yêu cầu đổi điểm nhận của riêng kiện B sau lần giao thất bại, cần hồ sơ sửa đổi cho B, kiểm lại tuyến và năng lực phương án mới. Nếu đề nghị làm thay đổi hạn cam kết hoặc phát sinh phí, phải xác định ai có quyền chấp thuận và hiệu lực từ đâu. Không chỉnh `QD-CHAPNHAN-901` như thể từ đầu đã có địa chỉ mới; không áp thay đổi đó cho A đã giao. Nhánh này không được cộng thêm vào nhật ký chính khi tính tổng COD hay số lần giao.

## 7. Nghiệm thu phát hành và đánh giá lại

Phát hành chính sách cần kiểm được ảnh hưởng tới luồng hàng thật, không chỉ kiểm màn hình lưu cấu hình thành công.

| Tình huống kiểm thử | Kết quả bắt buộc của thiết kế trong bài |
| --- | --- |
| Hai chấp thuận nằm hai phía mốc hiệu lực | Chọn đúng bản theo mốc đã quy định, giữ múi giờ và căn cứ |
| Đúng khách nhưng sai sản phẩm hoặc chiều tuyến | Không áp ngoại lệ của khách sang phạm vi khác |
| Hai ngoại lệ cùng quyền ưu tiên và cùng hiệu lực | Chặn tự chọn; nêu hai bản xung đột và chủ thể xử lý |
| Bản riêng hết hạn, không có dự phòng được phép | Chờ quyết định, không lấy bản mới nhất tùy ý |
| Chấp thuận trước mốc, lấy hàng sau mốc | Giữ bản theo mốc ràng buộc đã được định nghĩa |
| Đổi đối tác giữa hai lần giao | Kiểm tương thích; giữ lần giao cũ, phạm vi kiện và cam kết gốc |
| POD offline đến sau khi bản mới áp dụng | Xác minh thời điểm và nhiệm vụ; không dùng thời điểm nhận thay mốc nghiệp vụ |
| Gửi lại cùng sự kiện sau nâng phiên bản | Không tăng số lần giao, kết quả hay khoản thu |
| Một kiện sửa địa chỉ, kiện khác đã giao | Hồ sơ sửa đổi chỉ tác động phạm vi đã được chấp thuận |
| Quay lại phương án trước do bản mới lỗi | Giữ bản lỗi trong lịch sử và danh sách quyết định bị ảnh hưởng |
| Đánh giá lại kết quả chọn nhầm | Có lý do, người duyệt, trước/sau và kế hoạch xử lý hậu quả |
| Tiền đã thu nhưng bảng kê nộp thiếu | Giữ thực thu, mở chênh lệch; không sửa số tiền theo bản chính sách mới |

Đánh giá thử trên các hồ sơ đại diện trước phát hành cần bao gồm vận đơn mới và hàng đang ở mỗi trạng thái quan trọng. Nếu so sánh quyết định cũ/mới, chỉ ghi nhận khác biệt trong phạm vi thử; không đồng thời đổi cam kết hàng đang chạy. Các nghiệp vụ thay đổi thật phải đi qua quyết định riêng đã được cho phép.

Cần phân công chủ sở hữu cho nội dung dịch vụ, ngoại lệ khách, tuyến/vùng, khả năng đối tác và dữ liệu tài chính. Người cập nhật kỹ thuật không mặc nhiên có quyền duyệt mọi điều khoản. Khi có xung đột, hồ sơ phải chỉ ra công việc nào bị chặn và bên nào vẫn đang giữ hàng, thay vì để một thông báo “không có policy” làm mất trách nhiệm xử lý.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Mọi tra cứu đều lấy phiên bản mới nhất | Vận đơn cũ đổi số lần giao hoặc điều kiện COD không có căn cứ | Xác định mốc ràng buộc, lưu bộ đã áp dụng và loại quyết định |
| Dùng tên khách hoặc tên tỉnh làm phạm vi | Ngoại lệ áp nhầm tài khoản, tuyến ngược hoặc địa chỉ ngoài vùng | Dùng định danh, vai trò, chiều tuyến và phiên bản vùng được xác minh |
| “Khách VIP” luôn thắng mọi quy tắc | Giao cho đối tác không có khả năng thực hiện, nhận sai phạm vi | Tách điều khoản được tùy biến khỏi điều kiện tương thích bắt buộc |
| Ghi đè nội dung bản cũ hoặc xóa bản thu hồi | Không thể giải thích các quyết định trước đây | Giữ bản bất biến, phát hành sửa đổi/thu hồi có dấu vết và mốc hiệu lực |
| Lưu một bản trên đơn rồi dùng cho mọi chặng | Không phân biệt cam kết với năng lực của đối tác mới | Lưu căn cứ theo quyết định: vận đơn, kiện, chặng, lần giao và khoản tiền |
| Đổi ngày nhận dữ liệu thành ngày xảy ra | POD offline bị áp bản mới, trạng thái lịch sử bị đánh giá sai | Giữ hai thời điểm, bằng chứng và kết quả xác minh tại mốc chốt |
| Sửa chính sách để làm tiền thực thu khớp nộp | Mất khoản thiếu và không truy người phải xử lý | Bảo toàn chứng từ thu/nộp, mở chênh lệch; điều chỉnh nghĩa vụ phải có hồ sơ riêng |
| Đổi đối tác rồi xóa nhiệm vụ cũ | Đứt chuỗi giữ hàng, số lần giao bị đặt lại hoặc mất POD | Kết thúc/chuyển phạm vi có căn cứ, liên kết nhiệm vụ tiếp, giữ lịch sử và bằng chứng bàn giao |

## Bài thực hành

Bốn bài dưới đây độc lập, chỉ dùng dữ kiện của từng bài. Cần trình bày cả kết luận được phép và phần chưa đủ căn cứ; không cộng dồn các vận đơn, lần giao hoặc khoản COD giữa các bài.

### Bài 1. Chọn bản ở ranh giới hiệu lực

Dịch vụ giả định chọn phiên bản theo lúc chấp thuận vận đơn. `DV-A` có hiệu lực trước `10/06/2027 00:00 +07:00`, `DV-B` từ đúng mốc đó. `KH-X-02` chỉ tương thích `DV-A` cho tuyến HN → DN. Không có ngoại lệ kế tiếp và không cho phép dùng bản nền khi thiếu thỏa thuận khách.

- `VD-1`: chấp thuận `09/06 23:59:59`, nhận hàng `10/06 08:00`, đúng khách/tuyến.
- `VD-2`: đề nghị chấp thuận đúng `10/06 00:00:00`, đúng khách/tuyến.
- `VD-3`: đề nghị chấp thuận `09/06 23:50`, cùng khách nhưng DN → HN.

**Yêu cầu:** Lập bảng phiên bản nền đủ điều kiện, tính hợp lệ của ngoại lệ khách, kết quả chấp thuận/chờ và dữ kiện cần lưu. Không tạo một phụ lục mới bằng suy đoán.

### Bài 2. Đối tác đổi năng lực và POD đến muộn

Vận đơn `VD-2K` chốt quyền giao tách, tối đa hai lần có kết quả thực hiện theo từng kiện; cùng một lần đi có thể có nhiều chi tiết kiện. Kiện A có COD 250.000 đồng; kiện B có COD 450.000 đồng. Nhiệm vụ B-01 được giao cho đối tác B trước 09:00. Từ 12:00, B không nhận nhiệm vụ COD mới; nhiệm vụ đã giao được rà soát riêng.

POD xác minh được A giao lúc 11:45, thu 250.000 đồng, dữ liệu đến 12:20 và gửi lại 12:21 cùng mã. Kiện B không giao được lúc 11:50 do người nhận vắng, chưa thu. Quỹ xác nhận nhận nộp 240.000 đồng. Điều hành muốn tạo nhiệm vụ mới cho B lúc 13:00; đối tác C đang hỗ trợ đủ điều kiện cũ.

**Yêu cầu:** Lập bảng kết quả hàng/tiền, số lần giao theo các kết quả đã cho, quyết định phân công mới và hồ sơ bàn giao cần bổ sung. Chỉ ra việc nào không được sửa chỉ vì năng lực B đổi.

### Bài 3. Hai ngoại lệ chồng nhau và một sửa đổi giữa hành trình

`KH-Z-04` và `TUYEN-Z-07` cùng có hiệu lực, cùng thứ tự ưu tiên cho việc xác định thời gian lưu kiện B: bản thứ nhất ghi 48 giờ, bản thứ hai ghi 24 giờ. Chưa có quy tắc giải quyết xung đột. Kiện A trong cùng vận đơn đã giao, kiện B đang do đối tác P giữ. Khách đề nghị đổi B sang điểm nhận Q; chưa có xác nhận điểm Q hỗ trợ COD, chưa có thỏa thuận đổi hạn hoặc phí.

**Yêu cầu:** Viết phiếu xử lý gồm phần bị chặn, trách nhiệm giữ hàng đang còn, các xác nhận cần lấy và các bản ghi phải được bảo toàn. Sau khi tìm được quy tắc đúng, mô tả cách lưu quyết định sửa mà không xóa dấu vết ban đầu.

### Bài 4. Sửa lựa chọn nhầm nhưng không cấp lại lượt giao

Dịch vụ giả định ràng buộc phiên bản theo lúc chấp thuận. `DV-C1` cho hai lần có kết quả thực hiện trên một kiện đối với chấp thuận trước `15/07/2027 08:00 +07:00`; `DV-C2` cho một lần từ đúng mốc đó. Không có ngoại lệ khách. Toàn bộ các mốc sau thuộc ngày 15/07 và múi giờ trên:

| Mốc | Dữ kiện đã được xác minh |
| --- | --- |
| 07:55 | Vận đơn `VD-31` được chấp thuận cho kiện X, COD 360.000 đồng; hệ thống chọn nhầm `DV-C2`, lưu quyết định `QD-SAI-31` |
| 10:00 | Lần `LG-31` thực hiện nhưng người nhận vắng, kiện chưa giao, chưa thu COD |
| 14:00 | Bộ xử lý theo `QD-SAI-31` ghi hết lượt, mở yêu cầu hoàn `YC-H-31`; chưa có phê duyệt hoàn hoặc bằng chứng xuất/nhận hoàn |
| 15:00 | Đối tác P không nhận nhiệm vụ COD mới; C vẫn đủ khả năng COD trên tuyến với điều kiện cam kết cũ |
| 16:00 | Kiểm lại thấy P đang giữ X; chưa có bàn giao cho C. Chủ sở hữu xác nhận lỗi chọn phiên bản nhưng chưa duyệt phương án xử lý hậu quả |

Điều hành đề nghị đưa toàn mạng về `DV-C1`, xóa lần `LG-31` và đánh dấu hủy hoàn để giao lại ngay.

**Yêu cầu:** Thiết kế hồ sơ đánh giá lại với bảng kết quả trước/sau: bản đúng và căn cứ, số lần đã dùng/còn lại, hàng/tiền thực tế, quyết định nào phải chờ duyệt và những kiểm tra/bằng chứng cần có trước khi C được nhận việc. Viết ba tiêu chí nghiệm thu ngăn việc sửa hồ sơ biến thành xóa lịch sử hoặc tự cho phép giao.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1: Xét đúng mốc và kiểm cả bộ tương thích.**

   | Vận đơn | Nền đủ điều kiện tại mốc xét | Ngoại lệ khách | Kết quả có thể ghi |
   | --- | --- | --- | --- |
   | `VD-1` | `DV-A`, vì chấp thuận trước 00:00 | `KH-X-02` đúng khách, chiều tuyến và nền | Dùng bộ đã nêu nếu các điều kiện còn lại đủ; ngày nhận hàng sau mốc không đổi căn cứ |
   | `VD-2` | `DV-B`, vì đúng 00:00 thuộc khoảng mới | `KH-X-02` không tương thích nền B; không có bản kế tiếp | Chờ thỏa thuận hợp lệ, không chấp thuận bằng cách ghép ngoại lệ cũ vào nền mới |
   | `VD-3` | `DV-A` theo thời điểm đề nghị | Sai chiều tuyến nên không được dùng `KH-X-02` | Chờ điều kiện của DN → HN hoặc quyết định có thẩm quyền; không tự dùng nền khi dự phòng bị cấm |

   Hồ sơ phải giữ định danh khách, sản phẩm, chiều tuyến, mốc có múi giờ, mã từng bản, kết quả kiểm tương thích và lý do chấp thuận/chờ. Đối với hồ sơ đang đề nghị, chỉ lưu kết quả lựa chọn và điều kiện còn thiếu, không tự ghi đã chấp thuận dịch vụ. Đó là căn cứ tái dựng quyết định, không chỉ là ngày sửa cuối của tài liệu.

2. **Bài 2: Giữ kết quả cũ, kiểm năng lực cho nhiệm vụ mới.**

   | Phạm vi | Hàng và số lần có kết quả đã cho | COD |
   | --- | --- | --- |
   | A | Đã giao; một lần có kết quả, có POD xác minh | Thực thu 250.000, nộp 240.000, thiếu nộp 10.000 đồng |
   | B | Chưa giao; một lần thất bại đã ghi, còn tối đa một lần theo giới hạn giả định | Chưa thu 450.000; đây là phần chưa thu, không phải tiền đã thu rồi thiếu nộp |
   | Toàn vận đơn | Giao một phần, không được đóng B | Tổng thực thu 250.000; không cộng bản gửi lại thành 500.000 |

   Tại 13:00, không tạo nhiệm vụ COD mới cho B. C là phương án đủ khả năng theo dữ kiện nhưng còn cần chấp thuận phân công, phạm vi kiện B và xác nhận bàn giao của hai bên. Ghi rõ bên giữ được xác nhận hiện tại; không kết luận C đã nhận chỉ từ tên phương án. Giữ POD, khoản thu và lần thất bại cũ, bởi đổi năng lực không làm sự việc đã xảy ra biến mất và đổi đối tác không đặt lại bộ đếm.

3. **Bài 3: Chặn quyết định xung đột, không làm mất người giữ hàng.**

   | Thành phần phiếu | Nội dung cần ghi |
   | --- | --- |
   | Công việc đang bị chặn | Tự chọn thời gian lưu và triển khai điểm nhận Q khi chưa có bộ điều kiện đủ căn cứ |
   | Người đang giữ | P giữ kiện B theo dữ kiện; yêu cầu đổi điểm không phải bàn giao |
   | Xác nhận cần lấy | Chủ sở hữu giải quyết xung đột 24/48 giờ; điều kiện Q hỗ trợ COD; quyền chấp thuận địa chỉ, hạn và phí |
   | Dữ liệu giữ nguyên | POD/kết quả A, hai bản xung đột, bộ gốc, yêu cầu khách, lịch sử giữ B và mọi khoản thu đã có |
   | Hồ sơ sau xử lý | Quyết định mới liên kết quyết định trước, người duyệt, lý do, nội dung trước/sau, phạm vi chỉ B và mốc hiệu lực |

   Không tự chọn 24 giờ vì nghiêm hơn hoặc 48 giờ vì có lợi hơn. Cần giải quyết quyền ưu tiên trước, rồi kiểm phương án thay đổi. Trong thời gian chờ, người điều hành vẫn phải có đầu mối xử lý/lưu giữ B; việc chờ làm rõ không cấp quyền giữ kiện vô hạn. Nếu hạn xử lý sắp đến, chuyển người có thẩm quyền quyết định biện pháp trong phạm vi được phép, không để lỗi cấu hình che mất hàng còn đang trong mạng.

4. **Bài 4: Sửa căn cứ, giữ sự việc và xử lý hậu quả có phê duyệt.**

   | Mục | Hồ sơ trước đánh giá lại | Kết quả xác minh và đề xuất tại 16:00 |
   | --- | --- | --- |
   | Bản áp dụng | Lưu nhầm `DV-C2` trong `QD-SAI-31` | Bản đúng là `DV-C1` vì chấp thuận 07:55 trước mốc 08:00. Đề xuất quyết định hiệu chỉnh liên kết bản sai, không sửa đè như chưa từng sai |
   | Lượt giao | Có `LG-31`; bộ xử lý đã ghi hết lượt theo giới hạn một | Một lượt đã dùng vẫn được giữ; còn tối đa một lượt theo giới hạn hai, không phải hai lượt mới |
   | Hàng và người giữ | Có yêu cầu hoàn; P vẫn giữ X, chưa có xuất/nhận hoàn | Không thay sự việc: X chưa giao và P còn giữ. Không biến yêu cầu hoàn thành bằng chứng hàng đã về |
   | Tiền | COD phân bổ 360.000, chưa thu | Vẫn 360.000 cần thu khi đủ điều kiện giao; thực thu 0, chưa có khoản thu để kết luận thiếu nộp |
   | `YC-H-31` | Mở do kết luận hết lượt sai, chưa được duyệt | Đề xuất hủy/điều chỉnh theo thẩm quyền; chưa được tự ghi đã hủy khi phương án chưa duyệt, giữ dấu vết chuyển đổi |
   | Phương án tiếp | Chưa bàn giao cho C, P không nhận nhiệm vụ COD mới | Kiểm lại C, duyệt nhiệm vụ đúng kiện và căn cứ `DV-C1`; có bàn giao P → C được C chấp nhận trước khi kết luận C giữ X |

   Chủ sở hữu đã xác nhận lỗi chưa có nghĩa mọi hành động khắc phục được phép thực hiện ngay. Hồ sơ hiệu chỉnh cần nguồn mốc chấp thuận, lỗi lựa chọn, quyết định trước/sau được đề xuất, người phê duyệt, danh sách bản ghi bị ảnh hưởng và trách nhiệm thực hiện từng việc. Không đưa toàn mạng về C1, vì các chấp thuận từ 08:00 vẫn thuộc C2 theo giả định và không nằm trong bằng chứng sai của VD-31.

   Ba tiêu chí nghiệm thu mẫu:
   - Khi hiệu chỉnh được duyệt, hệ thống nối quyết định mới với `QD-SAI-31`, giữ mốc 07:55 và giải thích vì sao C1 hợp lệ; không ghi lùi thời điểm người dùng đã biết lỗi.
   - Khi tính lượt tiếp theo, `LG-31` vẫn tồn tại và được tính một lần; cùng một bản gửi lại không tăng hoặc xóa lượt, không tạo khoản thu 360.000 khi chưa giao.
   - Trước khi triển khai lại, yêu cầu hoàn có xử lý đã duyệt, nhiệm vụ C đủ điều kiện hiện tại và bên nhận xác nhận chuyển giữ. Chưa đủ một trong các điều kiện thì giữ công việc chờ, không tự ghi đã giao lại hay đã hủy hoàn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thời điểm đưa bản chính sách lên hệ thống không thể tự thay mốc hiệu lực nghiệp vụ?
2. Một phụ lục riêng của khách cho phép giao tách có đủ để phân công đối tác không hỗ trợ giao tách không? Vì sao?
3. Lưu duy nhất mã phiên bản trên đầu đơn hàng có bỏ sót căn cứ nào trong vận đơn nhiều kiện, nhiều chặng?
4. POD đến sau mốc đổi năng lực đối tác có nhất thiết làm kết quả giao thuộc bản mới không? Cần phân biệt hai góc nhìn thời gian nào?
5. Nếu một vận đơn đã giao đủ nhưng bảng kê nộp COD thiếu tiền, phát hành phiên bản mới có thể làm đóng chênh lệch đó không?
6. Khác biệt giữa sửa quyết định chọn nhầm chính sách và sửa một POD gắn nhầm kiện là gì?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Hai mốc trả lời hai câu hỏi khác nhau.** Thời điểm đưa lên cho biết cấu hình sẵn sàng khi nào; hiệu lực nghiệp vụ cho biết bản được phép chi phối quyết định nào trong phạm vi nào. Còn phải kiểm phê duyệt, khoảng hiệu lực và mốc ràng buộc đã định; nhập trễ không tự cấp quyền áp hồi tố.
2. **Không đủ.** Phụ lục chỉ thay những điều khoản đã được cho phép, không tạo năng lực vận hành cho đối tác. Cần giữ quyền giao tách đã chấp thuận rồi chọn phương án tương thích hoặc có sửa đổi được duyệt; không hạ cam kết khách bằng cách bỏ qua giới hạn thực hiện.
3. **Có.** Một đơn có thể sinh vận đơn ở các thời điểm khác nhau, một kiện có sửa đổi riêng và nhiệm vụ mới có đối tác khác. Cần giữ bộ cam kết ở đúng phạm vi, căn cứ phân công và kiểm năng lực từng chặng/lần giao, cùng quan hệ khoản thu; một mã trên đơn không thay được các quyết định đó.
4. **Không nhất thiết.** Phải xác minh thời điểm xảy ra, nhiệm vụ, POD và điều kiện áp cho công việc đó. Tách điều đã xảy ra có bằng chứng khỏi điều hệ thống biết tại mốc báo cáo; bổ sung đánh giá khi dữ liệu đến không có nghĩa sửa báo cáo cũ như đã biết trước.
5. **Không.** Tiền đã thu và tiền quỹ nhận là dữ kiện có chứng từ; bản mới không đổi được chênh lệch ngoài thực tế. Giữ số thu/nộp và đầu mối xử lý, chỉ ghi điều chỉnh nghĩa vụ khi có hồ sơ được duyệt, không làm tiền thiếu biến mất bằng thay cấu hình.
6. **Đối tượng đính chính khác nhau.** Chọn nhầm cần kiểm lại đầu vào và bộ quy tắc của quyết định, còn POD sai kiện cần xác minh/đính chính bằng chứng và quan hệ sự kiện. Việc này không tự cho phép việc kia; cả hai đều phải giữ bản gốc, căn cứ sửa, người duyệt và kết quả trước/sau để truy vết.

</details>

## Checklist nghiệm thu

- [ ] Mỗi quy tắc chỉ rõ khách dịch vụ, sản phẩm, chiều tuyến, đối tác/vai trò và phạm vi kiện chịu tác động.
- [ ] Phiên bản đã phát hành không bị sửa đè; có nguồn phê duyệt, lý do thay đổi và liên kết bản thay thế/thu hồi.
- [ ] Khoảng hiệu lực, múi giờ và mốc xét được phân biệt với ngày công bố hoặc ngày nhập cấu hình.
- [ ] Hai hồ sơ ở hai phía và đúng ranh giới hiệu lực cho kết quả chọn bản có giải thích.
- [ ] Bộ nền–ngoại lệ–tuyến được kiểm tương thích; xung đột cùng ưu tiên có người giải quyết, không tự chọn giá trị thuận tiện.
- [ ] Cam kết gốc được giữ khi đổi đối tác, đồng thời nhiệm vụ mới bị chặn nếu năng lực hiện tại không đáp ứng.
- [ ] Sửa đổi giữa hành trình có phạm vi, trước/sau, người duyệt và mốc hiệu lực; không lan sang kiện đã giao ngoài phạm vi sửa.
- [ ] Quét/POD trùng hoặc đến muộn giữ định danh sự kiện, thời điểm xảy ra/ghi nhận và căn cứ xác minh; không tăng lượt giao hay làm lùi trạng thái đã chứng minh.
- [ ] Khoản thu COD và bảng kê nộp vẫn truy được đúng kiện/lần giao/người thu; đổi bản không che chênh lệch hoặc biến tiền chưa thu thành thiếu nộp.
- [ ] Hiệu chỉnh/thu hồi giữ quyết định gốc, danh sách ảnh hưởng và trách nhiệm giữ hàng; chỉ đóng từng việc khắc phục khi có phê duyệt và bằng chứng tương ứng.

## 8. Ghi nhớ khi rà soát một thay đổi chính sách

Một phiên bản dùng được phải trả lời được **đúng ai, đúng công việc, đúng phần hàng và đúng mốc thời gian**. Kết quả lựa chọn cần giải thích vì sao bộ quy tắc đó hợp lệ, không chỉ trả về một mã để hệ thống khác tự đoán.

Trong hành trình đang chạy, giữ riêng ba câu hỏi: đã cam kết gì với khách, ai còn đủ khả năng thực hiện bước tiếp theo, và ngoài thực tế đã xảy ra điều gì. Bảo toàn quan hệ này giúp thay đổi chính sách mà không làm mất lịch sử nhận giữ, không cấp thêm lần giao giả, không nhân đôi COD và không đóng sớm phần việc còn mở.

## Tài liệu tham khảo

- [UPS Việt Nam: Điều khoản và Điều kiện](https://www.ups.com/vn/vi/support/shipping-support/legal-terms-conditions): điểm tra cứu tài liệu điều kiện theo dịch vụ và thị trường. Dùng để đối chiếu cách quản lý nguồn điều khoản; các phiên bản DV/KH/CAP trong bài là dữ liệu học tập, không lấy từ UPS.
- [DHL Việt Nam: Terms of Use](https://www.dhl.com/vn-en/home/footer/terms-of-use.html): phần dẫn chiếu điều kiện vận chuyển lưu ý khác biệt theo địa điểm xuất phát. Tham khảo để tránh coi một điều khoản hiển thị trên web là bộ quy tắc chung cho mọi tuyến và mọi nước.
- [GS1: EPCIS Standard, phần trường chung của sự kiện](https://ref.gs1.org/standards/epcis/2.0.1/): tra cứu định nghĩa `eventTime` và `recordTime` để phân biệt thời điểm được khai báo xảy ra với thời điểm kho sự kiện ghi nhận. Chuẩn dữ liệu sự kiện không tự quyết định mốc ràng buộc hợp đồng hoặc quyền sửa chính sách của doanh nghiệp.
