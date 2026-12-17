# Thông tin cần có để tạo yêu cầu lấy hàng và giao hàng

> **Trọng tâm bài học:** Xác định bộ dữ liệu đủ để quyết định nhận dịch vụ, xếp lịch và kiểm nhận đúng phạm vi kiện, thay vì coi mọi trường trên biểu mẫu đều bắt buộc cùng lúc. **Nguyên tắc cốt lõi:** Yêu cầu, danh sách dự kiến và COD kế hoạch không thay thế bằng chứng bàn giao, kết quả giao hoặc khoản tiền thực thu; mọi thay đổi phải giữ được nguồn, quyền và phiên bản áp dụng.

## Mục tiêu học tập

- Phân biệt dữ liệu của đơn hàng, yêu cầu dịch vụ, kiện, vận đơn và lần giao tại từng cổng nghiệp vụ.
- Thiết kế điều kiện bắt buộc theo thời điểm, đặc tính dịch vụ và người chịu trách nhiệm bổ sung dữ kiện.
- Kiểm chứng khả năng xếp lịch từ điểm lấy/giao, liên hệ, khung thời gian, thông tin kiện và chỉ dẫn đã được chấp thuận.
- Tính đúng phạm vi COD kế hoạch, thực thu và chênh lệch nộp tiền khi chỉ nhận hoặc giao một phần hàng.
- Xử lý gửi lại, xung đột nội dung và sửa yêu cầu mà không tạo thêm nhiệm vụ hoặc làm mất bằng chứng đã phát sinh.

## Bối cảnh và phạm vi

Một yêu cầu có tên người gửi, số điện thoại và địa chỉ người nhận chưa chắc đã đủ để tổ chức lấy hàng. Nhân viên còn cần biết lấy ở cổng nào, hàng sẵn sàng lúc nào, có bao nhiêu kiện, kiện nào có điều kiện riêng và ai được quyết định khi thực tế khác khai báo. Ngược lại, bắt người gửi nhập trước mọi mã chuyến, người giao hoặc bằng chứng giao hàng sẽ biến dữ liệu chưa thể biết thành các giá trị giả.

Bài học xây dựng bộ thông tin đầu vào theo **quyết định vận hành cần thực hiện**, thay vì gom tất cả thành một biểu mẫu “thông tin đơn”. Các mã, địa điểm, thời gian, số tiền và chính sách trong ví dụ là dữ liệu học tập của một dịch vụ giả định. Chúng không phải danh sách trường bắt buộc chung cho mọi nhà vận chuyển.

## 1. Phân biệt yêu cầu với hàng đã được tiếp nhận

Các đối tượng phải được giữ riêng ngay từ bước nhập liệu:

| Đối tượng | Ý nghĩa tại bước tiếp nhận | Điều chưa được phép suy ra |
| --- | --- | --- |
| Đơn hàng | Nhu cầu thương mại của khách; có thể gồm nhiều dòng hàng, nhiều nguồn xuất | Một đơn luôn bằng một kiện hoặc một lần lấy |
| Yêu cầu lấy/giao | Đề nghị cung cấp dịch vụ cho một phạm vi hàng, điểm lấy, điểm giao và điều kiện cụ thể | Gửi yêu cầu là nhà vận chuyển đã nhận hàng hoặc đã chấp thuận mọi điều kiện |
| Kiện hàng | Đơn vị vật lý dự kiến hoặc đã đóng, cần nhận diện và kiểm nhận riêng | Số kiện khai báo là số kiện thực nhận |
| Vận đơn | Hồ sơ phạm vi dịch vụ vận chuyển, liên kết các kiện theo mô hình đã thống nhất | Có vận đơn hoặc nhãn là đã bàn giao kiện |
| Lần giao | Một lượt thực hiện giao với phạm vi hàng và kết quả cụ thể | Tạo yêu cầu giao nghĩa là đã có một lần giao thực tế |

Trong bài, yêu cầu lấy/giao là đầu vào cho việc kiểm khả năng và tổ chức dịch vụ. Khi đủ điều kiện, hệ thống có thể tạo vận đơn hoặc cấp mã nhãn trước ngày lấy; đó là cấp hồ sơ, không phải bằng chứng nhận giữ. Lần giao cuối được lập ở công đoạn phát phù hợp, không được dùng số lần người gửi bấm nút tạo yêu cầu làm số lần giao.

Một đơn có thể tách thành hai yêu cầu vì hai kho sẵn sàng khác ngày. Một yêu cầu có thể gồm nhiều kiện nhưng không nhất thiết được tiếp nhận đủ cùng lúc. Nếu mô hình cho phép gom nhiều đơn thương mại vào một đợt lấy, phải giữ quan hệ chi tiết, không thay mọi mã đơn bằng một ô ghi chú tự do.

## 2. Chọn trường bắt buộc theo từng cổng nghiệp vụ

“Bắt buộc” phải đi cùng **thời điểm cần biết, điều kiện áp dụng và người chịu trách nhiệm cung cấp**. Khối lượng có thể chưa được cân chính thức lúc tạo nháp, nhưng không thể coi một giá trị ước tính là số đo đã nghiệm thu. Địa chỉ hoàn có thể lấy từ cấu hình khách hàng nếu đã được xác nhận; không cần bắt nhập lại, nhưng phải lưu bản căn cứ dùng cho yêu cầu này.

| Cổng | Cần đủ gì để đi tiếp? | Ví dụ thiếu dữ kiện | Kết quả phù hợp |
| --- | --- | --- | --- |
| Lưu nháp | Chủ thể tạo, mã nháp và phần đã nhập có thể khôi phục | Chưa có giờ sẵn sàng | Lưu nháp, không điều phối |
| Gửi yêu cầu | Phạm vi hàng, điểm lấy/giao, người liên hệ và dịch vụ đủ để kiểm khả năng | Chỉ ghi “kho cũ” nhưng khách có hai kho | Yêu cầu bổ sung, chỉ rõ mục thiếu |
| Chấp thuận để xếp lịch | Khả năng phục vụ, thời gian, điều kiện hàng, tiền/phí và chỉ dẫn đã được chấp thuận | Điểm giao không nhận COD theo phương án chọn | Chờ phương án khác hoặc từ chối đúng lý do |
| Giao nhiệm vụ lấy | Điểm tiếp cận, khung sẵn sàng, liên hệ và danh sách dự kiến có phiên bản | Tòa nhà cần lịch vào cổng nhưng chưa đăng ký | Chưa phân công chuyến lấy có hiệu lực |
| Xác nhận lấy thực tế | Mã kiện, số đo cần kiểm, tình trạng, phạm vi được hai bên chấp nhận | Khai ba kiện, chỉ đưa ra hai kiện | Ghi nhận riêng hai kiện; giữ phần chưa nhận mở |
| Tổ chức giao cuối | Chỉ dẫn giao đang hiệu lực, phạm vi kiện, điều kiện nhận và COD | Khách đề nghị đổi người nhận nhưng chưa được duyệt | Chờ xác minh hoặc xử lý theo quyền đã định |

Không nên khóa mọi lần lưu nháp chỉ vì chưa đủ điều kiện xuất chuyến. Cũng không nên cho “bỏ qua kiểm tra” bằng cách nhập số 0 cho khối lượng, sao chép địa chỉ người gửi sang địa chỉ hoàn hoặc chọn mặc định “không COD” khi chưa được xác nhận.

Mỗi quy tắc nên nêu được ba kết quả khác nhau:

- **Thiếu:** chưa có dữ kiện hoặc chưa xác định được giá trị; cần người bổ sung.
- **Không hợp lệ:** đã có dữ kiện nhưng sai định dạng, sai đơn vị hoặc tự mâu thuẫn.
- **Không phục vụ được:** dữ kiện có thể đúng, nhưng cấu hình dịch vụ không đáp ứng. Không bắt người dùng sửa một địa chỉ đúng thành địa chỉ sai chỉ để qua kiểm tra vùng.

## 3. Bộ thông tin về các bên, điểm lấy và điểm giao

### 3.1. Các bên và phạm vi quyền

Không dùng một trường “khách hàng” cho mọi vai trò. Hồ sơ cần xác định bên đặt dịch vụ, người giao hàng tại nguồn, người nhận cuối, bên trả phí và bên hưởng tiền thu hộ nếu có. Những vai trò này có thể cùng một tổ chức nhưng không mặc nhiên trùng nhau.

| Nhóm dữ liệu | Nội dung cần chốt | Giá trị vận hành |
| --- | --- | --- |
| Bên đặt dịch vụ | Mã khách, đơn vị đặt, người tạo, quyền tạo cho kho/đơn liên quan | Ngăn một chi nhánh tạo thay kho không thuộc phạm vi được phép |
| Bên giao tại nguồn | Tên/vai trò liên hệ, kênh liên lạc, người có quyền xác nhận nhận thiếu hoặc đổi lịch | Nhân viên biết hỏi ai khi hàng chưa sẵn sàng |
| Bên nhận | Cá nhân/tổ chức nhận, liên hệ, điều kiện nhận thay nếu dịch vụ có | Phân biệt người có thể gọi hỏi đường với người được nhận hàng |
| Bên trả phí | Tài khoản hoặc vai trò chịu phí, phương thức theo thỏa thuận | Không suy phí vận chuyển nằm trong COD |
| Bên hưởng COD | Định danh đã được xác nhận theo hồ sơ khách | Không chuyển tiền theo nội dung ghi chú do người nhận nhập |
| Bên quyết định ngoại lệ | Ai được đổi địa chỉ, giảm phạm vi lấy, giao một phần hoặc yêu cầu hoàn | Chỉ dẫn có nguồn và thẩm quyền rõ ràng |

Số điện thoại đúng định dạng chỉ chứng minh được định dạng. Ngay cả khi liên lạc thành công, vẫn cần quy tắc xác minh người đó có quyền đổi chỉ dẫn hay không. Một nhân viên bảo vệ giúp mở cổng không mặc nhiên có quyền nhận kiện, ký POD hoặc quyết định thu ít tiền hơn.

### 3.2. Địa chỉ cần phục vụ được, không chỉ hiển thị đẹp

Tách địa chỉ thành phần phục vụ tra cứu và phần hướng dẫn tiếp cận. UPU mô tả S42 bằng các thành phần địa chỉ cùng khuôn mẫu theo quốc gia; điều này là căn cứ tham khảo để thiết kế dữ liệu có cấu trúc, không phải một danh sách đơn vị hành chính dùng chung cho mọi nơi. Xem [UPU: Addressing Solutions](https://www.upu.int/en/Postal-Solutions/Programmes-Services/Addressing-Solutions).

Bộ dữ liệu phù hợp có thể gồm:

- Địa chỉ người gửi khai nguyên văn và phiên bản đã chuẩn hóa.
- Quốc gia/khu vực và các cấp địa chỉ theo thị trường đang phục vụ; mã bưu chính khi áp dụng.
- Số nhà, đường, tòa nhà, tầng/phòng, cổng hoặc cửa nhập hàng nếu cần để tới đúng điểm.
- Mã địa điểm nội bộ của khách và mã điểm vận hành được hệ thống phân giải, nếu có.
- Ghi chú tiếp cận: hạn chế giờ vào, xe được phép, yêu cầu liên hệ trước, nơi chờ bàn giao.
- Tọa độ và nguồn xác nhận nếu sử dụng; không tự coi ghim bản đồ là đủ thay địa chỉ và kiểm vùng.
- Kết quả xác minh, người xác nhận và phạm vi khả năng phục vụ đã kiểm.

Điểm lấy thực tế có thể khác địa chỉ xuất hóa đơn. Địa chỉ nhận hoàn có thể khác cả hai. Người phân tích cần chốt quy tắc dùng địa chỉ hoàn mặc định hay cho phép theo yêu cầu, mốc đóng băng dữ liệu và người duyệt thay đổi.

Không âm thầm thay địa chỉ gốc bằng kết quả gợi ý. Nếu hệ thống chuyển một tên địa bàn cũ sang danh mục mới, cần giữ dữ liệu nguồn và căn cứ đối chiếu. Khi chưa xác định được điểm, trạng thái phù hợp là chờ xác minh, không tự chọn kết quả đầu tiên của công cụ tìm kiếm địa chỉ.

### 3.3. Thời gian phải có đủ ngữ nghĩa

“Lấy buổi chiều” chưa đủ cho một chuyến cần đăng ký giờ vào kho. “Giao trước 17 giờ” phải nói rõ ngày, múi giờ, phạm vi kiện và đó là yêu cầu mong muốn hay điều kiện dịch vụ đã được chấp thuận.

Cần phân biệt:

1. **Thời điểm hàng sẵn sàng:** từ khi kho có thể đưa hàng ra bàn giao.
2. **Khung tiếp nhận của nguồn:** khoảng kho cho phép nhân viên hoặc phương tiện đến.
3. **Khung lấy đã được chấp thuận:** lịch thực hiện được hai bên chốt; có thể hẹp hơn khung nguồn.
4. **Yêu cầu thời gian giao:** mong muốn của khách, chưa tự trở thành cam kết.
5. **Hạn hoặc khung giao đã chấp thuận:** căn cứ đánh giá dịch vụ, lưu cùng phiên bản quy tắc.
6. **Thời điểm sự việc thực tế và thời điểm hệ thống nhận dữ liệu:** được bổ sung từ vận hành, không nhập thay bằng ngày tạo yêu cầu.

Khi nhập một khoảng thời gian, cần kiểm đầu không sau cuối, có ngày/múi giờ phù hợp và không xung đột với tình trạng chuẩn bị hàng. Nếu dự kiến lấy từ 14:00 nhưng kho chỉ sẵn sàng lúc 15:00, hệ thống cần yêu cầu chọn lại hoặc chấp thuận phương án phù hợp; không tự sửa cả hai mốc mà không lưu dấu vết.

## 4. Bộ thông tin về hàng và phạm vi kiện

### 4.1. Nhận diện và lượng khai báo

Mô tả “hàng tiêu dùng, ba thùng” giúp phân loại sơ bộ nhưng không đủ để biết ba thùng có cùng đơn hay không, có được lấy một phần hay phải nhận cả bộ, và một thùng thiếu sẽ ảnh hưởng COD nào.

| Trường/nhóm | Cách mô tả đúng | Điều cần tránh |
| --- | --- | --- |
| Mã tham chiếu của khách | Mã đơn hoặc yêu cầu bên khách, kèm bên cấp và loại đối tượng | Giả định mã giống nhau ở hai khách là cùng đơn |
| Số kiện dự kiến | Số đơn vị vật lý nguồn dự định bàn giao; có đánh dấu dự kiến | Đổi thành số thực nhận ngay khi bấm chấp thuận |
| Mã kiện | Mã nội bộ hoặc mã ngoài đã liên kết; xác định cấp trước hay tại lúc đóng | Dùng mã SKU làm mã duy nhất của mọi kiện chứa SKU đó |
| Nội dung/loại hàng | Mô tả đủ để kiểm điều kiện dịch vụ; khai rõ đặc tính cần xử lý | Một ô “hàng khác” nhưng vẫn tự kết luận phù hợp |
| Số lượng bên trong | Dòng hàng, đơn vị tính, lô/sê ri khi nghiệp vụ cần | Coi ba kiện là ba sản phẩm |
| Khối lượng/kích thước | Giá trị và đơn vị theo từng kiện hoặc phạm vi có nghĩa; ghi là khai báo hay đã đo | Tổng 12 kg được gán vào từng kiện, làm thành 36 kg |
| Bao gói và hỗ trợ xếp dỡ | Tình trạng sẵn sàng, yêu cầu pallet, người hỗ trợ, xe nâng nếu có | Tự suy rằng nhân viên lấy phải đóng gói hoặc có thiết bị nâng |
| Điều kiện riêng | Dễ vỡ, hướng đặt, kiểm đồng nhận, phương án xử lý được chấp thuận | Ghi điều kiện trong ghi chú nhưng không kiểm năng lực đáp ứng |

GS1 sử dụng SSCC để định danh đơn vị logistics trong hệ thống của GS1, tách danh tính đơn vị vật lý khỏi thông tin giao dịch liên quan. Đây là căn cứ tham khảo về nguyên tắc liên kết định danh; ví dụ trong bài dùng mã kiện giả định, không khẳng định mọi doanh nghiệp bắt buộc dùng SSCC. Xem [GS1: What is a Logistics unit and how is it identified?](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-).

### 4.2. Có thể nhận một phần hay không?

Thông tin này cần được chốt trước khi nhân viên tới nguồn nếu dịch vụ cho phép. Có ba câu hỏi tách biệt:

- **Lấy một phần:** nếu nguồn chỉ có hai trong ba kiện, có được nhận hai kiện và để phần còn lại mở không?
- **Giao một phần:** nếu đã nhận đủ ba kiện nhưng người nhận chỉ nhận một kiện, có được ghi nhận kết quả theo từng kiện không?
- **Mở kiện để giao một phần nội dung:** có được mở một kiện và giao một số món bên trong không? Cho phép giao tách theo kiện không đồng nghĩa cho phép mở kiện.

Quy tắc cần gắn với phạm vi hàng, điều kiện phê duyệt, phân bổ COD, phần còn lại sẽ đi tiếp hay hủy và ai được quyết định. Giá trị chưa xác định phải dẫn tới xác minh, không mặc định thành “có” cho thuận tiện.

Đối với hàng phải giao nguyên bộ, thông tin quan hệ bộ cần đủ rõ để việc chỉ nhận một kiện bị phát hiện. Đây là điều kiện nghiệp vụ, không thể thay bằng ghi chú “cẩn thận” trên nhãn.

## 5. Bộ thông tin dịch vụ, tiền và chứng từ

### 5.1. Dịch vụ và bằng chứng phải tương thích

Cần lưu sản phẩm dịch vụ được chọn, vùng/điểm phục vụ đã kiểm, phiên bản điều kiện và lựa chọn bổ sung đã được chấp thuận. Một nút “giao có ký nhận” cần được chuyển thành điều kiện xác nhận phù hợp: ai được nhận, bằng chứng gắn với kiện nào, kết quả từ chối/nhận một phần được ghi thế nào và tình huống mất kết nối được xử lý ra sao.

Không nên yêu cầu POD tại thời điểm tạo yêu cầu. Điều cần có trước là **quy tắc và loại bằng chứng sẽ cần thu**, còn bằng chứng thực tế phát sinh khi giao. Tương tự, lúc tạo yêu cầu chỉ có danh sách bàn giao dự kiến, chưa có xác nhận người vận chuyển đã thực nhận.

Trang hướng dẫn tạo nhãn của UPS nêu thông tin gửi/nhận, dữ liệu kiện và lựa chọn dịch vụ như các nhóm đầu vào. Đây là ví dụ thực tế cho việc tách nhóm dữ liệu; không được suy từ đó rằng in nhãn đã hoàn tất lấy hàng hoặc mọi dịch vụ đều cùng một hợp đồng. Xem [UPS Việt Nam: Create and Print Shipping Labels](https://www.ups.com/vn/en/support/shipping-support/print-shipping-labels).

### 5.2. COD không phải mọi khoản tiền trên đơn

Hồ sơ cần nói rõ có thu hộ hay không, loại tiền, số tiền, phạm vi được thu và căn cứ phân bổ khi lấy/giao một phần. Phí vận chuyển, giá trị khai báo, số tiền được bảo vệ theo điều kiện dịch vụ và COD là những đại lượng riêng.

| Nội dung | Câu hỏi cần chốt |
| --- | --- |
| COD kế hoạch | Thu bao nhiêu cho phần hàng nào? Tổng có khớp chi tiết? |
| Điều kiện phát sinh thu | Thu khi nhận từng kiện hay theo điều kiện nguyên bộ? Có được giao khi chưa đủ tiền không? |
| Phí dịch vụ | Ai trả, trả theo phương án nào, có nằm trong COD hay được thanh toán riêng? |
| Thay đổi phạm vi | Nhận thiếu hoặc hủy một kiện ảnh hưởng khoản thu nào? Ai phê duyệt số mới? |
| Thực thu | Khoản thực tế do ai nhận, gắn kiện/lần giao và chứng từ nào? Phát sinh sau, không tự điền bằng kế hoạch |
| Nộp và đối soát | Bảng kê nộp gắn các khoản thu nào? Chênh lệch được ai xử lý? Không đóng ngay khi giao xong |

Ví dụ một đơn COD 900.000 đồng gồm ba kiện có phân bổ 350.000, 250.000 và 300.000 đồng. Nhân viên chỉ nhận hai kiện đầu thì 600.000 đồng là phạm vi COD kế hoạch của phần đã nhận, nếu chính sách cho phép. Không thể chia lại 900.000 đồng cho hai kiện chỉ vì một kiện chưa sẵn sàng. Khoản 300.000 đồng chưa phát sinh thu không phải tiền thất thoát.

Nếu khách chỉ khai một tổng tiền nhưng yêu cầu cho phép giao tách, hồ sơ cần chờ cách phân bổ được chấp thuận. Người giao không được tự phân bổ khi đứng trước cửa người nhận. Khi không có COD, ghi rõ “không thu hộ theo phương án này” sau xác nhận, không dùng thiếu dữ liệu hoặc số tiền rỗng làm bằng chứng không COD.

### 5.3. Chứng từ đầu vào và dữ liệu liên hệ

Tùy hàng/dịch vụ, có thể cần bảng kê nội dung, chỉ dẫn xử lý, căn cứ nhận thay hoặc chứng từ mà quy trình nhận hàng yêu cầu. Danh mục phải do điều kiện dịch vụ và người có thẩm quyền xác định, không thu gom giấy tờ tùy tiện. Với hàng có yêu cầu chuyên biệt, khi chưa đủ căn cứ thì giữ yêu cầu chờ xác minh; bài này không thay thế kiểm tra pháp lý hoặc điều kiện nhận gửi của đơn vị thực hiện.

Nên lưu mã chứng từ, loại, phiên bản, bên cung cấp và phạm vi kiện liên quan. Gắn một tệp vào yêu cầu không chứng minh tệp đã được kiểm hoặc áp dụng cho mọi kiện trong yêu cầu.

Thông tin liên hệ chỉ cung cấp cho vai trò cần dùng trong thời gian thực hiện. Bản ghi lỗi hoặc bảng xuất dùng để kiểm thử nên dùng mã tham chiếu/giá trị che phù hợp, không lặp đầy đủ địa chỉ, số điện thoại và giấy tờ cá nhân ở mọi log. Mọi ví dụ dưới đây dùng mã liên hệ giả định; mã đó không phải số điện thoại để thực hiện liên lạc.

## 6. Từ đầu vào đến quyết định điều phối có căn cứ

```mermaid
flowchart TD
    A["Khách tạo nháp và phạm vi hàng"] --> B["Gửi yêu cầu có mã tham chiếu"]
    B --> C["Kiểm danh tính, địa chỉ, kiện và thời gian"]
    C --> D{"Đủ dữ kiện để kiểm khả năng?"}
    D -->|Chưa| E["Chờ bổ sung, nêu trường và người xử lý"]
    E --> C
    D -->|Đủ| F["Kiểm dịch vụ, điều kiện hàng, COD và phí"]
    F --> G{"Phương án được chấp thuận?"}
    G -->|Chưa| H["Chờ xác minh hoặc trả kết quả không phục vụ"]
    G -->|Có| I["Chốt phiên bản để xếp lịch lấy"]
    I --> J["Phân công lấy với danh sách dự kiến"]
    J --> K["Kiểm nhận từng kiện và ghi bàn giao thực tế"]
    K --> L["Giữ riêng phần đã nhận và chưa nhận"]
    L --> M["Tổ chức giao và thu bằng chứng đúng phạm vi"]
```

Mỗi quyết định trả về cần nêu trạng thái yêu cầu, phần hàng bị ảnh hưởng, mã lỗi hoặc lý do có thể hành động được và người cần xử lý. Thông báo “đơn không hợp lệ” không giúp kho biết cần cân lại kiện, xác minh địa chỉ hay chờ phê duyệt COD.

Một hợp đồng kết quả nghiệp vụ có thể bao gồm:

| Thành phần trả về | Ví dụ minh họa | Không có nghĩa là |
| --- | --- | --- |
| Mã yêu cầu | `REQ-821` | Đã có bàn giao vật lý |
| Phiên bản được xét | `v2`, căn cứ dịch vụ `DV-N-v4` | Mọi bản sửa sau này đều tự áp dụng |
| Quyết định | `ACCEPTED_FOR_SCHEDULING` | Đã hoàn thành lấy hàng |
| Phạm vi | Kiện dự kiến `K-A`, `K-B`, `K-C` | Đã nhận đủ ba kiện |
| Cảnh báo/hạn chế | Chưa cho đổi người nhận ngoại tuyến | Người vận hành được bỏ qua điều kiện nhận |
| Chờ xử lý | Không có, hoặc chỉ rõ `K-C` thiếu khối lượng | Được tự điền mặc định để chốt |

### Mã yêu cầu và gửi lại khi mất kết nối

Cần tách mã tham chiếu đơn thương mại, mã yêu cầu gửi dịch vụ, mã chống gửi trùng và phiên bản nội dung. Một đơn có thể cần yêu cầu bổ sung hợp lệ; vì vậy “trùng mã đơn thì bỏ” không phải quy tắc đầy đủ.

Trong mô hình minh họa:

- Khách tạo khóa gửi `SEND-821-01` cho một nội dung cụ thể, trong phạm vi tài khoản của mình.
- Gửi lại cùng khóa và cùng nội dung sau mất mạng trả về `REQ-821` cùng kết quả đã có, không tạo thêm yêu cầu/chuyến lấy.
- Cùng khóa nhưng nội dung khác là xung đột cần xử lý rõ, không tùy ý chọn bản sau.
- Sửa địa chỉ hoặc COD thực hiện bằng yêu cầu sửa có phiên bản, người chấp thuận và kết quả riêng; không ngụy trang thành gửi lại dữ liệu cũ.
- Nếu chưa rõ máy chủ đã tiếp nhận hay chưa, người dùng tra cứu/đối chiếu theo khóa gửi trước khi tạo yêu cầu mới.

Bản quét ở các công đoạn sau cũng có định danh sự kiện và phạm vi nghiệp vụ riêng. Chống tạo trùng yêu cầu không thay được chống ghi nhận hai lần cùng một khoản thu hoặc cùng một kết quả giao.

## 7. Ví dụ hoàn chỉnh: ba kiện khai báo, hai kiện được tiếp nhận

### 7.1. Dữ kiện và cấu hình đã chấp thuận

Dịch vụ giả định vận chuyển các kiện hàng thông thường trong hai vùng phục vụ học tập `VUNG-N` và `VUNG-S`. Không áp dụng mô hình nhận nguyên bộ. Toàn bộ địa chỉ dưới đây là địa điểm giả định trong danh mục bài tập, không dùng để đi giao ngoài đời.

| Nhóm | Dữ kiện |
| --- | --- |
| Khách đặt | `KH-A`, cửa hàng A; mã đơn thương mại `DH-821`; bên hưởng COD cũng là `KH-A` theo hồ sơ đã kiểm |
| Điểm lấy | `DC-LAY-01`: Kho A, lô A1, đường Minh Họa, khu N1 thuộc `VUNG-N`; bàn giao tại cổng 2, không dùng cửa văn phòng |
| Liên hệ nguồn | `LH-NGUON-01`, vai trò trưởng ca; hồ sơ liên hệ riêng đã được kiểm, được xác nhận hàng sẵn sàng và phạm vi bàn giao |
| Điểm giao | `DC-GIAO-01`: Tòa B, số B2, đường Mô Phỏng, khu S1 thuộc `VUNG-S`; khách nhận tại sảnh C, không yêu cầu mang lên tầng |
| Người nhận | `LH-NHAN-01`; không cho nhận thay trong phương án đã chốt; lịch sử xác minh ở hồ sơ liên hệ |
| Thời gian | Ngày học tập D1, hàng sẵn sàng 14:00; kho cho vào 14:00–16:30; khung lấy được chấp thuận 14:30–15:30; mọi giờ dùng UTC+07:00 |
| Giao | Yêu cầu giao ban ngày D2; phương án được chấp thuận là giao tách theo từng kiện; không mở kiện để tách nội dung |
| Hoàn | Điểm hoàn `DC-HOAN-01`, đã xác nhận trong hồ sơ `KH-A`; chỉ chuyển hoàn khi có chỉ dẫn hợp lệ theo dịch vụ |
| Phí | Phí dịch vụ được thanh toán riêng theo tài khoản khách; không cộng vào COD trong tình huống |
| Nhận thiếu | Được nhận các kiện thực có; kiện chưa nhận vẫn mở để khách đặt lịch bổ sung hoặc hủy có xác nhận |

Thông tin kiện ở phiên bản `v2`:

| Kiện | Nội dung khai báo | Khối lượng khai báo | Kích thước khai báo | COD phân bổ |
| --- | --- | ---: | --- | ---: |
| `K-A` | Hai món hàng A | 2 kg | 30 × 20 × 15 cm | 350.000 đồng |
| `K-B` | Một món hàng B | 3 kg | 40 × 25 × 20 cm | 250.000 đồng |
| `K-C` | Một món hàng C | 1 kg | 25 × 20 × 10 cm | 300.000 đồng |
| Tổng | Ba kiện dự kiến, bốn món khai báo | 6 kg | Không cộng ba kích thước thành một kích thước kiện | 900.000 đồng |

Ở đây 6 kg là tổng khai báo, không phải khối lượng thực cân đã nghiệm thu. Chính sách bài tập quy định phải ghi số cân thực khi lấy; chênh lệch được xử lý theo phương án đã duyệt, không tự sửa cước hoặc COD để làm khớp. Không có hàng yêu cầu điều kiện xử lý chuyên biệt trong ví dụ.

### 7.2. Diễn biến từ tạo đến lấy hàng

| Mốc | Dữ kiện mới | Quyết định và kết quả được phép |
| --- | --- | --- |
| D1 09:00 | Khách gửi `SEND-821-01`; v1 thiếu cổng lấy và chỉ khai tổng COD | Lưu `REQ-821`, trả chờ bổ sung; chưa điều phối; chỉ rõ cần điểm bàn giao và phân bổ COD để cho phép giao tách |
| D1 09:02 | Ứng dụng gửi lại cùng khóa, cùng nội dung do không thấy phản hồi | Trả lại `REQ-821`; không tạo yêu cầu thứ hai |
| D1 10:00 | Người có quyền bổ sung cổng, khung nguồn và phân bổ theo bảng; gửi thay đổi được xác nhận thành v2 | Kiểm lại khả năng, chốt `ACCEPTED_FOR_SCHEDULING`, lưu căn cứ `DV-N-v4` |
| D1 11:00 | Điều phối giao nhiệm vụ `LAY-821-01` với ba kiện dự kiến, khung lấy đã chấp thuận | Ghi đã phân công lấy; chưa ghi đã nhận ba kiện |
| D1 15:00 | Kho chỉ đưa `K-A`, `K-B`; `K-C` chưa đóng xong | Theo chính sách nhận thiếu, hai bên xác nhận A/B; C là chưa bàn giao, vẫn do nguồn giữ |
| D1 15:05 | A cân thực 2,1 kg, B cân thực 3,0 kg; đã xác nhận cách xử lý chênh khai báo theo quy trình giả định | Lưu số khai và số thực riêng; nhận hai kiện theo chứng từ `BG-821-01`; tổng thực nhận 5,1 kg |
| D1 16:00 | Khách đề nghị hủy phần chưa lấy `K-C`, được đúng người chấp thuận | Đóng phần yêu cầu chưa nhận C theo lý do hủy; không ghi hoàn C, không giảm tiền thực thu vì chưa thu C |

Giả sử công cụ cấp trước vận đơn `VD-821` tham chiếu ba kiện dự kiến. Kết quả sau hủy phải giữ được lịch sử C từng nằm trong kế hoạch và việc C chưa vào mạng. Phạm vi vận chuyển thực nhận còn A/B, với phiên bản điều chỉnh được xác nhận; không xóa dòng C để che sai lệch khai báo. Bài không quy định mọi nhà vận chuyển phải cấp vận đơn trước lấy theo cách này.

### 7.3. Thông tin đầu vào hỗ trợ xử lý giao và COD như thế nào?

Ngày D2, người nhận nhận A trong lần `LG-A-01` và trả 350.000 đồng, có POD gắn riêng A. B chưa giao vì người nhận chưa bố trí được thời gian; lần `LG-B-01` có kết quả chưa thành công, chưa thu tiền. Sau đó B giao được ở `LG-B-02`, có POD và khoản thu 250.000 đồng.

Thiết bị gửi lại sự kiện giao A do mất mạng; bản tin phân công cũ cũng đến sau POD. Vì hồ sơ có mã kiện, phạm vi lần giao và định danh bằng chứng:

- Bản gửi lại cùng sự việc không tạo thêm một khoản thu 350.000 đồng.
- Phân công đến muộn được giữ lịch sử, không kéo A về đang đi giao.
- POD của A không hoàn tất B hoặc C; C được giải thích bằng hủy trước tiếp nhận.
- Tổng COD thực thu A/B là **600.000 đồng**, bằng 350.000 + 250.000, không phải 900.000 đồng ban đầu.
- Bảng kê nộp tiền chỉ xác nhận 590.000 đồng thì mở chênh lệch **10.000 đồng** so với thực thu của A/B. Không gọi 300.000 đồng của C là thiếu nộp, không giảm POD hoặc khoản thu A/B để cân tiền.

Sản phẩm đầu ra của hồ sơ sau các diễn biến:

| Phạm vi | Kế hoạch ban đầu | Kết quả được xác nhận | Phần cần tiếp tục xử lý |
| --- | --- | --- | --- |
| Yêu cầu `REQ-821` | Lấy ba kiện theo v2 | Đã nhận A/B; C hủy trước tiếp nhận theo thay đổi có căn cứ | Không còn nhiệm vụ lấy C; lịch sử v1/v2 và hủy vẫn còn |
| Nhận hàng | Ba kiện, tổng khai 6 kg | Hai kiện, thực cân 5,1 kg, chứng từ `BG-821-01` | Không suy đã kiểm đủ nội dung bên trong nếu công đoạn chỉ kiểm bao kiện |
| Vận đơn `VD-821` | Ba kiện trong kế hoạch cấp trước | Phạm vi thực nhận A/B; kết quả giao A/B có bằng chứng riêng | Không dùng C làm kiện hoàn hoặc kiện thất lạc trong mạng |
| COD | 900.000 đồng cho ba kiện dự kiến | Phần A/B kế hoạch 600.000; đã thu 600.000 | Đã nộp 590.000, còn sai lệch 10.000 chờ đối soát |
| Đơn `DH-821` | Bốn món hàng khai báo | Phần A/B có kết quả logistics; phần C chưa được vận chuyển | Trạng thái thương mại của dòng C do quy tắc bán hàng xử lý riêng |

### 7.4. Vì sao thiết kế đầu vào cần các phần đó?

1. **Điểm lấy và người liên hệ riêng** giúp phát hiện vấn đề cổng kho trước khi xe đến, không chỉ “địa chỉ hợp lệ” trên màn hình.
2. **Danh sách kiện dự kiến khác danh sách thực nhận** cho phép nhận thiếu có kiểm soát, xác định C chưa vào mạng và bên đang giữ C.
3. **Phân bổ COD theo kiện được phê duyệt** giúp giao một phần không tạo thu thừa; không phải nhân viên tự chia tiền tại điểm giao.
4. **Phiên bản và phạm vi chỉ dẫn** giải thích vì sao v1 chưa điều phối, v2 được xếp lịch, rồi C bị hủy mà lịch sử nhận A/B không bị viết lại.
5. **Định danh yêu cầu, kiện và sự kiện tách biệt** chặn ba loại trùng khác nhau: tạo trùng yêu cầu, nhận trùng kiện và thu trùng tiền.

Nhánh biên độc lập: nếu dịch vụ yêu cầu nhận nguyên bộ A/B/C, mốc 15:00 không được tự chấp nhận hai kiện. Phải ghi thực tế đã kiểm thấy gì, phần chưa đủ và người chờ quyết định; không phát hành xác nhận nhận đủ hoặc tạo thay quy tắc cho thuận tiện. Không cộng nhánh này vào kết quả tiền của tình huống chính.

## 8. Quy tắc nghiệm thu từ hồ sơ yêu cầu

| Mã | Điều kiện thử | Kết quả đạt |
| --- | --- | --- |
| NT-01 | Người tạo có quyền với khách nhưng không có quyền với kho được chọn | Không cho gửi dưới kho đó; nêu đúng phạm vi quyền thiếu |
| NT-02 | Điểm lấy đúng danh mục nhưng thiếu cổng/giờ nguồn mà phương án lấy yêu cầu | Cho lưu nháp; chưa giao nhiệm vụ lấy có hiệu lực |
| NT-03 | Địa chỉ có đủ cấu trúc nhưng ngoài vùng của sản phẩm chọn | Trả không phục vụ theo phương án này hoặc chờ phương án khác; không tự sửa địa chỉ |
| NT-04 | Chọn giao tách nhưng tổng COD chưa có căn cứ phân bổ | Chờ bổ sung/phê duyệt, không tự chia đều |
| NT-05 | Tạo yêu cầu thành công, chưa có sự kiện nhận giữ | Chỉ hiện trạng thái hồ sơ; không hiện đã lấy hàng |
| NT-06 | Cùng khóa gửi/cùng nội dung được gửi lại | Một yêu cầu, một kết quả xác nhận; không tạo thêm nhiệm vụ lấy |
| NT-07 | Cùng khóa gửi nhưng nội dung địa chỉ/COD khác | Báo xung đột; không âm thầm thay bản đã chốt |
| NT-08 | Nhận A/B trong danh sách dự kiến A/B/C | Chỉ A/B có bằng chứng thực nhận; C chưa nhận và có hướng xử lý riêng |
| NT-09 | Quét lại A khi kiểm nhận hai kiện | Không đếm thành hai kiện A; B chỉ được tính khi có căn cứ của B |
| NT-10 | Hủy C trước khi C được nhận; A/B đã đi | Không hủy toàn bộ vận chuyển A/B; không ghi C là đã hoàn |
| NT-11 | Nhận POD A, rồi bản phân công A cũ đến muộn | Lưu sự kiện, giữ kết quả giao có căn cứ; không tạo lần giao/thu mới |
| NT-12 | Thực thu A/B 600.000, nộp 590.000 | Chênh 10.000 được giữ mở có chủ thể; không lẫn COD chưa thu của C |

Các tiêu chí trên kiểm tra kết quả quan sát được trong hồ sơ và vận hành. Không đủ nếu chỉ kiểm nút “Tạo đơn” trả thành công hoặc tệp nhập có đủ số cột.

## Lỗi thường gặp và cách sửa

| Cách làm chưa đúng | Hệ quả vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Một địa chỉ dùng chung cho gửi, xuất hóa đơn và hoàn | Xe đến sai điểm, hàng hoàn về nơi không nhận | Tách mục đích địa chỉ; lưu bản đã chọn và căn cứ mặc định |
| Gộp người đặt, người giao nguồn và người nhận thành một liên hệ | Không biết ai được quyết định lúc nhận thiếu hoặc đổi chỉ dẫn | Ghi vai trò và quyền theo từng quyết định; liên hệ hỏi đường không thay quyền nhận |
| Khai ba kiện là tự đánh dấu đã nhận ba kiện | Sai trách nhiệm giữ hàng, truy tìm kiện chưa từng vào mạng | Tách dự kiến/thực nhận; chốt theo bằng chứng từng kiện |
| Khối lượng trống được nhập 0 để qua kiểm tra | Điều phối sai tải, ước tính phí không giải thích được | Giữ thiếu dữ liệu hoặc ước tính có nhãn; xác định cổng phải cân thực |
| Có COD tổng nhưng vẫn cho giao tách không phân bổ | Thu thừa/thiếu hoặc phải gọi xin quyết định tại cửa người nhận | Chốt phạm vi thu cùng phương án giao trước khi điều phối |
| Ghi chú “giao tận tay” được xem là đã có quyền nhận thay | Giao cho người không phù hợp điều kiện dịch vụ | Chuyển ghi chú thành quy tắc được xác minh và phương án bằng chứng |
| Gửi lại sau mất mạng bằng cách tạo yêu cầu mới | Hai nhân viên cùng đến lấy hoặc hai hồ sơ thu cho cùng hàng | Tra cứu theo khóa gửi; xử lý gửi lại và sửa nội dung thành hai loại thao tác |
| Sửa yêu cầu đã đi rồi xóa dữ liệu cũ | Mất khả năng giải thích nhãn, bàn giao và khoản thu đã phát sinh | Lưu phiên bản/phạm vi, kiểm tác động tới nhiệm vụ đang thực hiện và đối chiếu lại kết quả |

## Bài thực hành

### Bài 1. Xác định hồ sơ nào đủ để xếp lịch lấy

Ba yêu cầu độc lập cùng dùng dịch vụ lấy tại kho cần địa chỉ điểm lấy, liên hệ nguồn, khung sẵn sàng và danh sách kiện có khối lượng khai báo theo kg:

- `Y-A`: đủ điểm lấy/giao và liên hệ; hai kiện, mỗi kiện 2 kg; chỉ ghi giờ nguồn “sau khi đóng xong”, chưa có ngày/khung cụ thể.
- `Y-B`: đủ mọi nhóm trên; một kiện 5 kg; địa chỉ giao đúng nhưng ngoài vùng sản phẩm đã chọn. Chưa có phương án ngoại lệ được duyệt.
- `Y-C`: đủ dữ kiện và đã qua kiểm khả năng; một kiện 1 kg, không COD được khách xác nhận; khung nguồn và lịch lấy khớp nhau.

Hãy lập bảng kết luận cho từng yêu cầu: có thể lưu không, có được xếp lịch lấy không, lý do và việc cần làm tiếp theo. Không tự sửa dữ kiện.

### Bài 2. Nhận một phần và phạm vi COD

Đơn `DH-P` có ba kiện `P1`, `P2`, `P3`, COD được duyệt lần lượt 200.000, 450.000 và 150.000 đồng. Được lấy/giao tách theo kiện, không mở kiện. Khi nhân viên đến, nguồn chỉ bàn giao P1/P3, hai bên ký đúng hai kiện. P2 còn ở nguồn và khách chưa quyết định lấy tiếp hay hủy. Sau đó chỉ P1 được giao, có POD và thu đủ; P3 giao thất bại, chưa thu.

Yêu cầu lập bảng kết quả theo kiện và tổng: dự kiến nhận, thực nhận, đã giao, COD của phần nhận, thực thu và phần còn chờ quyết định. Nêu hai kết luận không được hiển thị trên đơn tổng.

### Bài 3. Gửi lại và sửa thông tin khi nguồn mất mạng

Tài khoản `KH-M` gửi khóa `SEND-M-01` cho yêu cầu hai kiện, điểm giao `D-A`, COD 500.000 đồng. Máy chủ đã tạo `REQ-M`, nhưng ứng dụng chưa nhận phản hồi. Một phút sau ứng dụng gửi cùng khóa/cùng nội dung. Sau đó nhân viên nhập cùng khóa nhưng đổi điểm giao thành `D-B` và COD 550.000 đồng. `REQ-M` đã được chấp thuận xếp lịch, chưa có xác nhận lấy hàng.

Hãy thiết kế bảng xử lý ba lần gửi, nêu dữ liệu cần giữ để đối chiếu và cách thực hiện yêu cầu sửa hợp lệ. Nếu sau đó có một bản quét mã của kiện, chỉ bản quét có đủ để kết luận đã nhận giữ không?

### Bài 4. Thiết kế quyết định thay đổi khi kết quả lấy chưa đồng bộ

Tình huống độc lập: `KH-T` có yêu cầu `REQ-T` v1 đã được chấp thuận, gồm `T1` và `T2`, COD phân bổ 120.000 và 280.000 đồng. Điểm lấy và giao đã qua kiểm khả năng; được lấy/giao tách theo kiện, không mở kiện. Người yêu cầu có quyền hủy phần chưa nhận, nhưng không được hủy bằng sửa biểu mẫu khi kiện đã được nhận giữ. Mọi mốc dưới đây cùng ngày, UTC+07:00.

- 14:00, hai bên ký nhận thực tế chỉ `T1` theo `BG-T-01`; `T2` chưa sẵn sàng, vẫn ở nguồn. Thiết bị người lấy mất mạng.
- 14:10, khách gửi yêu cầu thay đổi `CHG-T-02`: hủy cả hai kiện và đưa tổng COD về 0. Máy chủ chưa biết kết quả lấy nên đang hiển thị hai kiện đều chưa nhận.
- Quy tắc bài tập: khi hủy có thể xung đột với nhiệm vụ lấy đã xuất, hệ thống phải chờ xác minh phạm vi nhận thực tế trước khi áp dụng. Không có bằng chứng nào cho phép chấp thuận hủy `T1` sau nhận giữ trong dữ liệu này.
- 14:30, máy chủ nhận và xác minh `BG-T-01` đúng phạm vi `T1`; cùng bản tin được gửi lại lúc 14:31.
- Sau đó `T1` giao thành công với POD riêng, thu 120.000 đồng; bảng kê nộp chỉ xác nhận 110.000 đồng. Khách xác nhận hủy `T2` trước nhận giữ.

Lập bảng quyết định tại 14:10 và sau 14:31 cho từng kiện: dữ kiện đã biết, điều kiện còn thiếu, chỉ dẫn có thể áp dụng và nhiệm vụ tiếp theo. Tính riêng COD kế hoạch còn hiệu lực, thực thu, thực nộp và chênh lệch; nêu ba tiêu chí nghiệm thu có thể kiểm chứng. Không lấy trạng thái hiển thị tại 14:10 làm bằng chứng rằng chưa hề bàn giao.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Hồ sơ đủ để xếp lịch:**

   | Yêu cầu | Có thể lưu? | Xếp lịch theo phương án hiện tại? | Việc tiếp theo và lý do |
   | --- | --- | --- | --- |
   | `Y-A` | Có, lưu nháp/chờ bổ sung | Chưa | Xác nhận ngày và khung sẵn sàng vì điều phối chưa biết khi nào có thể lấy |
   | `Y-B` | Có, giữ kết quả không phục vụ của phương án này | Chưa | Chọn phương án có khả năng phục vụ hoặc trả từ chối có lý do; địa chỉ đúng không được sửa sai để vượt kiểm vùng |
   | `Y-C` | Có | Có thể chấp thuận để xếp lịch theo giả định đã PASS | Lập nhiệm vụ phù hợp; chưa ghi nhận giữ vì không có bằng chứng bàn giao |

2. **Nhận một phần và COD:**

   | Kiện | Dự kiến nhận | Thực nhận | Kết quả giao | COD phần thực nhận | Thực thu | Phần còn mở |
   | --- | --- | --- | --- | ---: | ---: | --- |
   | P1 | Có | Có | Đã giao, POD hợp lệ | 200.000 | 200.000 | Chưa có dữ kiện nộp/đối soát tiền |
   | P2 | Có | Chưa | Chưa thuộc phần đã nhận vận chuyển | 0 | 0 | Nguồn giữ; chờ quyết định lấy tiếp/hủy, COD dự kiến 450.000 chưa thu |
   | P3 | Có | Có | Lần giao thất bại, kiện chưa giao | 150.000 | 0 | Theo dõi kiện và chỉ dẫn giao tiếp/hoàn theo dịch vụ |
   | Tổng | 3 kiện | 2 kiện | 1 kiện đã giao | 350.000 | 200.000 | Không trộn các phần chưa thu với nghĩa vụ nộp tiền |

   COD kế hoạch ban đầu là 800.000 đồng; phần thực nhận P1/P3 là 350.000 đồng. Không hiển thị toàn bộ đơn đã giao hoặc 600.000 đồng là tiền thiếu nộp: 600.000 bằng tổng kế hoạch trừ thực thu, chưa phải khoản đã thu cần nộp, và đề chưa cho dữ kiện nộp tiền.

3. **Gửi lại khác với sửa:**

   | Lần gửi | Quyết định | Dấu vết phải giữ |
   | --- | --- | --- |
   | Đầu tiên `SEND-M-01`, D-A, 500.000 | Tạo duy nhất `REQ-M` | Tài khoản cấp khóa, nội dung, phiên bản, kết quả và thời điểm |
   | Cùng khóa/cùng nội dung | Trả lại `REQ-M` và kết quả đã có | Liên kết lượt gửi lại, không tạo nhiệm vụ lấy thứ hai |
   | Cùng khóa nhưng D-B, 550.000 | Báo xung đột, giữ bản được chấp thuận | Nội dung yêu cầu khác và lý do không áp dụng; không coi là lệnh sửa hợp lệ |

   Muốn sửa phải tạo thao tác thay đổi riêng, kiểm quyền, khả năng phục vụ D-B, tác động tới lịch/nhãn và phương án COD mới; lưu bản cũ, bản mới được duyệt và mốc hiệu lực. Khóa gửi không thay mã đơn thương mại hay mã sự kiện. Một bản quét chỉ là quan sát, chưa đủ kết luận nhận giữ nếu thiếu bằng chứng chấp nhận đúng phạm vi theo quy trình.

4. **Thay đổi khi lấy ngoại tuyến:**

   | Mốc và kiện | Kết luận được phép | Việc cần làm tiếp |
   | --- | --- | --- |
   | 14:10, T1/T2 | Đã tiếp nhận đề nghị thay đổi; chưa đủ căn cứ áp hủy vì nhiệm vụ lấy có thể đã thực hiện | Giữ bản v1 cùng đề nghị `CHG-T-02`; xác minh kết quả từng kiện, không đặt COD cả yêu cầu về 0 |
   | Sau 14:31, T1 | Đã nhận thực tế lúc 14:00 theo `BG-T-01`; không đủ điều kiện hủy bằng sửa yêu cầu | Giữ phạm vi vận chuyển T1/COD 120.000; trả kết quả không áp dụng hủy T1 và chuyển yêu cầu xử lý sau nhận cho người có quyền nếu khách còn nhu cầu |
   | Sau 14:31, T2 | Chưa nhận; việc hủy trước nhận được khách có quyền xác nhận | Áp hủy đúng T2, đóng phần nhiệm vụ còn chờ của T2, giữ lịch sử và không ghi chuyển hoàn |

   Bản gửi lại 14:31 không tạo lần nhận hay nhiệm vụ mới. COD kế hoạch ban đầu 400.000; sau hủy T2, phần còn hiệu lực 120.000; thực thu 120.000, thực nộp 110.000, chênh lệch cần xử lý **10.000 đồng**. 280.000 của T2 chưa từng thu không phải tiền thiếu nộp. POD của T1 và lịch sử thu giữ nguyên dù khách từng yêu cầu đưa tổng về 0.

   Ba tiêu chí nghiệm thu: (a) tại 14:10, nhận đề nghị không tự hủy kiện hay sửa COD khi chưa xác minh xung đột; (b) sau hai lần nhận cùng `BG-T-01`, chỉ T1 có một kết quả nhận giữ và chỉ T2 được hủy trước nhận; (c) sau POD/bảng kê, T1 vẫn đã giao, phần chênh 10.000 có người xử lý và không bị bù trừ bằng COD chưa thu của T2. Các tiêu chí này kiểm cả dữ kiện chưa biết lẫn kết quả đã được xác minh, thay vì đoán trạng thái vật lý từ màn hình.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao dữ liệu đủ để lưu nháp có thể chưa đủ để giao nhiệm vụ lấy có hiệu lực?
2. Có nhãn vận đơn và ba mã kiện chứng minh được số kiện thực nhận chưa? Cần thêm căn cứ gì?
3. Địa chỉ đúng định dạng nhưng ngoài vùng khác gì với địa chỉ thiếu dữ kiện? Hai trường hợp nên yêu cầu hành động khác nhau thế nào?
4. “Cho giao tách theo kiện” có cho phép mở kiện để giao vài món không? Vì sao phải chốt riêng?
5. Vì sao phải xác nhận rõ không COD, thay vì coi số tiền rỗng là không thu hộ?
6. Thời điểm máy chủ nhận dữ liệu có thể dùng thay thời điểm bàn giao ngoài thực tế không? Điều này tác động thế nào tới yêu cầu hủy đến trong lúc thiết bị mất mạng?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Lưu nháp bảo toàn phần đã nhập để bổ sung; điều phối cần điểm tiếp cận, khung sẵn sàng, liên hệ và phạm vi đã kiểm. Ép nhập đủ bằng giá trị giả hoặc điều phối từ nháp đều có thể tạo chuyến không thực hiện được.
2. Chưa. Nhãn và mã có thể cấp từ kế hoạch; cần xác nhận chấp nhận đúng từng kiện, thời điểm, bên giao/nhận và chứng từ theo quy trình để kết luận thực nhận.
3. Ngoài vùng là không đáp ứng theo cấu hình dịch vụ dù điểm có thể hoàn toàn đúng; cần phương án khác hoặc từ chối có lý do. Thiếu dữ kiện chưa xác định được điểm thì cần bổ sung/xác minh, không giả định ngoài vùng hay tự đổi địa chỉ.
4. Không. Giao từng kiện giữ nguyên đơn vị vật lý, còn mở kiện làm thay đổi phạm vi kiểm nội dung, bằng chứng, lượng và phương án COD; cần điều kiện và quyền riêng.
5. Rỗng có thể là chưa cung cấp, không phải lựa chọn đã được xác nhận. Cần căn cứ không thu hộ để tránh giao hàng mà bỏ nghĩa vụ tiền chưa được quyết định, đồng thời giữ COD tách khỏi phí dịch vụ.
6. Không. Tiếp nhận muộn phản ánh lúc hệ thống biết, không thay sự việc đã được chứng minh; hủy đến giữa hai mốc phải xét điều kiện nhận thực tế và quyền thay đổi. Lưu cả hai mốc giúp giải thích và xử lý xung đột mà không xóa bàn giao đã xảy ra.

</details>

## Checklist nghiệm thu

- [ ] Mỗi nhóm dữ liệu có cổng cần biết, bên cung cấp và điều kiện bắt buộc xác định được.
- [ ] Vai trò đặt dịch vụ, giao nguồn, nhận cuối, trả phí và hưởng COD được tách hoặc xác nhận khi trùng nhau.
- [ ] Điểm lấy, điểm giao và điểm hoàn đúng mục đích, có dữ liệu tiếp cận cùng căn cứ đã xác minh.
- [ ] Khung sẵn sàng, lịch nguồn, lịch lấy và yêu cầu giao có ngày, múi giờ và mức chấp thuận rõ ràng.
- [ ] Danh sách kiện dự kiến không bị hiển thị như thực nhận; số đo khai báo và số thực kiểm có nhãn riêng.
- [ ] Điều kiện lấy một phần, giao từng kiện và mở kiện được xác định riêng, không suy quyền từ một lựa chọn chung.
- [ ] COD có loại tiền, phạm vi và cách phân bổ được duyệt; không nhập thiếu dữ liệu thành mặc định không thu hộ.
- [ ] Gửi lại cùng khóa/cùng nội dung không tạo thêm yêu cầu; khác nội dung tạo kết quả xung đột hoặc quy trình sửa riêng.
- [ ] Sửa/hủy khi đang lấy được kiểm theo từng kiện và giữ lịch sử, bằng chứng, người duyệt cùng mốc hiệu lực.
- [ ] Từ POD và bảng kê truy được thực thu, thực nộp và sai lệch, không trộn COD chưa thu với tiền đã thu chưa nộp.

## Ghi nhớ

Thông tin tốt để tạo yêu cầu không chỉ trả lời “gửi từ đâu đến đâu” mà phải đủ cho người vận hành quyết định **có thể nhận không, khi nào lấy, lấy phần nào, ai được quyết định và tiền nào được phép thu**. Mỗi dữ liệu cần có nguồn, mức xác nhận và thời điểm sử dụng phù hợp.

Hãy giữ ba ranh giới xuyên suốt: yêu cầu không phải bàn giao; danh sách dự kiến không phải thực nhận; COD kế hoạch không phải thực thu hoặc đã đối soát. Khi tách đúng các ranh giới đó ngay từ đầu, những tình huống nhận thiếu, giao một phần, quét trùng và đồng bộ muộn có thể được giải thích bằng hồ sơ thay vì sửa một ô trạng thái tổng.

## Tài liệu tham khảo

- [UPS Việt Nam: Create and Print Shipping Labels](https://www.ups.com/vn/en/support/shipping-support/print-shipping-labels): đối chiếu nhóm dữ liệu gửi/nhận, thông tin kiện và lựa chọn dịch vụ của một công cụ tạo nhãn cụ thể; không dùng làm điều kiện nhận hàng chung cho mọi hãng.
- [UPU: Addressing Solutions](https://www.upu.int/en/Postal-Solutions/Programmes-Services/Addressing-Solutions): tra cứu thành phần và khuôn mẫu địa chỉ theo S42, phân biệt chuẩn hóa địa chỉ với xác nhận khả năng phục vụ.
- [GS1: What is a Logistics unit and how is it identified?](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-): tham khảo nguyên tắc định danh đơn vị logistics và liên kết thông tin giao dịch; các mã kiện trong bài là mã học tập, không phải SSCC thực.
