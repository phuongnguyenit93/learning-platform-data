# Thỏa thuận về số lần giao, thời gian lưu và điều kiện chuyển hoàn

> Số lần giao là giới hạn của những lần thực hiện có căn cứ, không phải số lượt quét hoặc số thông báo gửi cho khách. Hết lượt giao hay hết thời gian lưu chỉ mở ra một quyết định nghiệp vụ; kiện chỉ được ghi đã hoàn khi có bằng chứng tiếp nhận hoàn đúng phạm vi.

## Mục tiêu học tập

- Phân biệt giới hạn tối đa, số lượt được cam kết và điều kiện công nhận một lần giao theo đúng phạm vi kiện.
- Tính hạn lưu từ sự kiện gốc, đơn vị thời gian, múi giờ và phiên bản gia hạn được chấp nhận.
- Lập quyết định giao lại hoặc xét hoàn khi giới hạn lượt, thời hạn và nhiệm vụ đang chạy cùng tác động.
- Kiểm chứng nhật ký quét, POD và bảng kê COD để không đếm lượt trùng, hoàn nhầm hoặc đóng sớm chênh lệch tiền.
- Thiết kế tiêu chí nghiệm thu cho điểm biên hết hạn, dữ liệu đến muộn và thay đổi chỉ dẫn sau bàn giao hoàn.

Một cấu hình “giao hai lần, lưu hai ngày rồi hoàn” nghe đơn giản nhưng để lại nhiều câu hỏi: hai lần tính cho vận đơn hay từng kiện, cuộc gọi có được tính, hai ngày bắt đầu ở sự kiện nào, khách hẹn lại có làm kéo dài thời hạn, ai được phê duyệt hoàn, và hàng vẫn ở nhân viên giao thì kho được xuất hoàn hay không? Nếu không làm rõ, cùng một dữ liệu có thể khiến nơi này tiếp tục giao nhưng nơi khác đã đưa hàng lên chuyến hoàn.

Bài học tập trung vào cách phân tích thỏa thuận vận hành và chuyển nó thành quy tắc, dữ liệu và tiêu chí nghiệm thu. Các mã, số tiền, mốc thời gian, giới hạn lượt và thời hạn bên dưới là **chính sách giả định phục vụ học tập**, không phải điều kiện mặc định của mọi đơn vị vận chuyển hoặc kết luận về quyền pháp lý của các bên.

## 1. Xác định đúng phạm vi trước khi thỏa thuận giới hạn

Cần phân biệt bốn đối tượng xuyên suốt việc giao, lưu và hoàn:

| Đối tượng | Điều được quản lý | Vì sao cần tách |
| --- | --- | --- |
| Đơn hàng | Yêu cầu thương mại và phần hàng khách mua | Đơn có thể được thực hiện bằng nhiều vận đơn hoặc nhiều kiện có kết quả khác nhau |
| Kiện hàng | Đơn vị vật lý đang được giữ và bàn giao | Kiện đã giao không được đưa vào lệnh hoàn chỉ vì kiện khác hết lượt |
| Vận đơn | Phạm vi dịch vụ vận chuyển theo cấu hình đã chấp nhận | Có thể tham chiếu nhiều kiện; kết quả tổng hợp không thay cho bằng chứng từng kiện |
| Lần giao | Một lượt thực hiện giao có định danh, phạm vi và kết quả riêng | Bản tin gửi lại không tạo thêm lượt; một lượt có thể ghi kết quả khác nhau cho các kiện cùng được mang đến |

Nếu dịch vụ quy định giới hạn ở cấp vận đơn, vẫn phải lưu được từng kiện có nằm trong phạm vi thực hiện của lượt đó hay không. Không suy “vận đơn giao lần hai” thành mọi kiện đã có hai lần giao. Cách tổng hợp số lượt ở đầu vận đơn phải được thống nhất riêng.

**Thỏa thuận dịch vụ, phân công giao và sự kiện thực tế là ba lớp khác nhau:**

- Thỏa thuận đặt ra điều kiện được phép làm và giới hạn cần tuân thủ.
- Phân công là kế hoạch giao kiện cho một lượt thực hiện. Tạo kế hoạch không chứng minh đã đến giao.
- Sự kiện và chứng từ cho thấy công việc thực tế xảy ra thế nào, đối với kiện nào và có đủ điều kiện được công nhận hay không.

Thay đổi kế hoạch không tự sửa thỏa thuận. Thay thỏa thuận cũng không được xóa lịch sử thực tế đã diễn ra.

## 2. Định nghĩa một lần giao được công nhận

Một mô tả dùng được cần nêu đủ: **định danh lần giao, tập kiện tham gia, hành động thực tế, bằng chứng, lý do kết quả, quy tắc tính lượt và người xác minh ngoại lệ**.

Có thể tổ chức hồ sơ tối thiểu như sau:

| Nhóm dữ liệu | Ví dụ trường nghiệp vụ | Ý nghĩa |
| --- | --- | --- |
| Nhận diện | `deliveryAttemptId`, mã kiện, mã vận đơn | Nối đúng lượt và đúng đối tượng, không dùng số thứ tự hiển thị làm khóa duy nhất |
| Phạm vi kế hoạch | Điểm giao, khoảng hẹn, người/đơn vị thực hiện, phiên bản phân công | Phân biệt nhiệm vụ được giao với thực tế đã thực hiện |
| Thực tế | Thời điểm bắt đầu, thời điểm đến hoặc thực hiện, kết quả từng kiện | Chỉ ra có thực hiện và kết quả nào thuộc kiện nào |
| Căn cứ | Tham chiếu nhật ký, xác nhận tiếp xúc hoặc POD theo quy trình | Đủ để kiểm tra kết quả, không thu thập dữ liệu cá nhân dư thừa |
| Lý do và quyết định | Mã lý do, `được tính lượt/chưa tính/chờ xác minh`, căn cứ duyệt | Tránh đánh đồng thất bại với lỗi của khách hoặc tự suy chi phí |
| Đồng bộ | Mã sự kiện, thời điểm phát sinh, thời điểm hệ thống nhận, nguồn ghi | Giữ đúng lịch sử khi mất mạng, gửi lại hoặc nhận sai thứ tự |

Trong một chính sách giả định, lượt được tính khi người giao thực sự thực hiện giao tại địa chỉ đã chấp nhận, trong điều kiện dịch vụ cho phép, và ghi đủ bằng chứng theo quy trình. Một cuộc gọi đặt lịch hoặc lần quét xuất kho chỉ là hoạt động hỗ trợ, không mặc nhiên là lần giao.

Nếu cùng mã sự kiện nhưng nội dung gửi lại khác kết quả gốc, đó là xung đột cần xác minh, không phải bản trùng được bỏ qua và cũng không phải một lượt mới.

Mỗi lần giao cần có kết quả theo kiện. Ví dụ `LG-11` mang `K-A` và `K-B` tới cùng một người nhận: khách nhận A nhưng từ chối B. Một bản ghi đầu lượt “giao một phần” chưa đủ; phải có chi tiết A thành công, B chưa giao cùng lý do và bằng chứng. Nếu lượt đó được công nhận cho cả hai, bộ đếm của A và B đều tăng một, nhưng chỉ B còn cần xử lý tiếp.

### Không đếm bằng các đại lượng thay thế

- **Số lượt quét:** cùng một kiện được quét lên xe, đến địa chỉ và quay về không phải ba lần giao.
- **Số bản tin:** gửi lại cùng `eventId` sau mất mạng không phải lần thực hiện mới.
- **Số cuộc gọi:** nhiều lần gọi có thể thuộc cùng một lượt hoặc chỉ là bước xác nhận trước giao.
- **Số ngày trên mạng:** một kiện lưu ba ngày không chứng minh đã được giao thử ba lần.
- **Số POD:** một lượt có thể có nhiều bằng chứng thành phần; số tệp ảnh không phải số lần giao.

Nếu một lượt bị báo thất bại do thiếu bằng chứng, không tự tính lượt và cũng không tự khẳng định chưa có thực hiện. Ghi hồ sơ chờ xác minh, chỉ định người xử lý và chặn quyết định không thể đảo ngược dựa trên dữ kiện đó.

## 3. Những điều phải chốt trong thỏa thuận

Bộ thỏa thuận không nên chỉ có hai ô “số lần giao” và “số ngày lưu”. Các nhóm dưới đây cần có cách hiểu thống nhất giữa tiếp nhận dịch vụ, điểm phát, đơn vị giao thuê ngoài, chăm sóc khách và chủ hàng.

| Nội dung cần chốt | Câu hỏi cần trả lời | Sản phẩm phân tích phù hợp |
| --- | --- | --- |
| Đối tượng áp dụng | Theo kiện, vận đơn hay phạm vi hàng nào? Có ngoại lệ hàng đặc thù? | Bảng phạm vi kèm cấu hình dịch vụ |
| Giới hạn lượt | Tối đa hay cam kết số lượt? Thành công có nằm trong số lượt không? | Định nghĩa bộ đếm và điều kiện kết thúc |
| Điều kiện tính lượt | Hành động nào được công nhận, lý do nào bị loại, thiếu bằng chứng xử lý ra sao? | Bảng quyết định lý do và căn cứ |
| Lịch giao lại | Ai được hẹn, khung nào được phép, ai xác nhận năng lực phục vụ? | Quy tắc đặt/đổi/hủy hẹn và phân công |
| Thời gian lưu | Bắt đầu từ đâu, tính giờ liên tục hay ngày làm việc, dùng múi giờ nào? | Đặc tả đồng hồ và ví dụ biên |
| Gia hạn hoặc tạm dừng | Ai duyệt, có hiệu lực lúc nào, phạm vi kiện nào? | Hồ sơ sửa đổi có phiên bản |
| Điều kiện hoàn | Hết lượt, hết thời gian, từ chối dứt khoát hoặc yêu cầu chủ hàng dẫn đến quyết định gì? | Bảng điều kiện, ưu tiên và chặn |
| Đích hoàn | Người nhận hoàn, địa chỉ, điều kiện tiếp nhận, xử lý đích không hợp lệ? | Chỉ dẫn hoàn và phương án ngoại lệ |
| Phí và COD | Khoản nào được thu, phí hoàn tính theo căn cứ nào, có được bù trừ không? | Bảng nghĩa vụ tiền tách khỏi kết quả hàng |
| Chứng từ và thông báo | Ai cần được báo, sự kiện nào cần xác nhận, thông báo thất bại có dừng công việc không? | Danh sách sự kiện và bằng chứng bắt buộc |
| Sửa quyết định | Sau khi đã giao cho nhà thầu hoàn, còn được hủy hoặc giao tiếp không? | Quy trình thay đổi theo điểm cam kết vật lý |

**“Tối đa hai lượt” khác “phải thực hiện đủ hai lượt”.** Với giới hạn tối đa, một lý do hoàn đủ điều kiện có thể kết thúc khả năng giao sớm hơn nếu chính sách cho phép. Ngược lại, nếu khách mua dịch vụ có cam kết giao lại và chưa phát sinh điều kiện loại trừ, không được dùng giới hạn tối đa để tùy tiện bỏ lượt còn lại. Chỉ tiêu năng suất nội bộ không thay được thỏa thuận dịch vụ.

## 4. Bảng quyết định tính lượt và hướng xử lý

Bảng sau minh họa một dịch vụ tính lượt ở cấp kiện. Đây là cấu hình mẫu cần được thay bằng chính sách thực tế trước khi triển khai.

| Tình huống | Tính lượt? | Hành động và bằng chứng cần giữ |
| --- | --- | --- |
| Đã đến đúng địa chỉ theo dịch vụ, người nhận vắng; đủ căn cứ theo quy trình | Có | Đóng kết quả lượt với lý do vắng; xem khả năng giao lại và thời gian còn lại |
| Người nhận nhận đúng kiện, có POD hợp lệ | Có | Ghi thành công cho kiện; dừng giao lại và loại kiện khỏi mọi phạm vi hoàn chưa thực hiện |
| Gọi đặt lịch nhưng chưa thực hiện giao | Không | Lưu cuộc hẹn; không làm cạn quyền giao của khách |
| Tạo phân công rồi hủy trước khi xuất phát vì điều phối nội bộ | Không | Giữ dấu vết hủy và lý do; có thể lập phân công mới nhưng không tăng bộ đếm |
| Xe hỏng, kiện chưa tới địa chỉ; không đáp ứng định nghĩa lượt | Không | Mở ngoại lệ vận hành, tổ chức giao lại theo thỏa thuận, không gán lý do khách vắng |
| Người giao nhập sai kết quả, dữ liệu xung đột với bằng chứng khác | Chờ xác minh | Không cộng/trừ tùy tiện; lưu hồ sơ điều chỉnh có thẩm quyền và liên kết bản gốc |
| Cùng kết quả được thiết bị gửi lại | Không tạo lượt mới | Nhận diện bản trùng; giữ một tác động nghiệp vụ của lượt và giao dịch thu liên quan |
| Khách từ chối nhận, đã xác minh đúng người và phạm vi | Theo quy tắc đã chốt | Ghi đúng lý do; kiểm tra có được chuyển xem xét hoàn ngay hay phải xin chỉ dẫn |
| Bản tin xác nhận giao đến muộn sau khi đã mở đề nghị hoàn | Xác minh hiệu lực | Đối chiếu thời điểm, phạm vi và bước hoàn thực tế; không chọn bản tin nhận sau cùng làm đúng |

Lý do không chỉ phục vụ thống kê. Nó quyết định khả năng giao tiếp, thông báo, việc có cần sửa địa chỉ, người có quyền quyết định và bằng chứng cần bổ sung. Cần tránh một mã “không giao được” dùng cho mọi nguyên nhân.

**Không suy trách nhiệm tiền từ việc tính lượt.** Một lượt được công nhận không tự tạo phí phát sinh. Phí giao lại, lưu kho hoặc hoàn phải căn cứ cấu hình và chứng từ riêng; không biến một lý do vận hành thành kết luận lỗi, phạt hoặc bồi thường.

## 5. Thời gian lưu: phải có mốc, lịch và quy tắc biên

Thời gian lưu có thể chỉ giai đoạn hàng nằm tại điểm phát chờ giao lại, hoặc thời gian khách được nhận tại điểm, hoặc khoảng chờ chỉ dẫn. Không trộn các loại này thành một đồng hồ chung. Kiện vẫn được giữ vật lý sau khi hết thời gian cho phép giao tiếp; việc hết hạn không làm mất nghĩa vụ theo dõi và bảo quản.

Một đặc tả đồng hồ cần ít nhất:

1. **Mốc khởi tạo:** sự kiện và điều kiện được công nhận, chẳng hạn thất bại đầu tiên đủ điều kiện.
2. **Phạm vi:** từng kiện, nhóm kiện có chung thời hạn, hoặc một hồ sơ dịch vụ được chỉ rõ.
3. **Cách tính:** số giờ trôi qua liên tục, ngày lịch hay ngày làm việc; nếu theo ngày làm việc thì lịch nào, phiên bản nào.
4. **Múi giờ và độ chính xác:** lưu thời điểm có múi giờ; không so sánh nhãn giờ từ hai địa bàn khác nhau như cùng giờ.
5. **Gia hạn/tạm dừng:** căn cứ, thẩm quyền, thời điểm hiệu lực, điều kiện tiếp tục.
6. **Điểm biên:** tại đúng hạn còn được mở lượt mới không, lượt đang thực hiện xử lý thế nào.
7. **Hành động khi hết hạn:** đưa vào kiểm tra, xin chỉ dẫn hay đủ điều kiện trình hoàn; không gọi chung là “tự hoàn”.

### Mẫu tính theo giờ liên tục

Giả sử chính sách `DV-L2/v1` quy định lưu chờ giao lại **48 giờ trôi qua** tính từ thất bại đầu tiên được xác minh của từng kiện, không dừng qua đêm. Một kiện có thất bại đầu tiên tại `D1 10:00`, múi giờ UTC+07, thì hạn gốc là `D3 10:00`. Các ký hiệu D1, D2, D3 là ba ngày lịch liên tiếp của bài học, không gắn với lịch nghỉ thực tế.

Đồng hồ lấy mốc phát sinh của thất bại sau khi sự kiện đã được xác minh đủ điều kiện, không lấy giờ máy chủ nhận hoặc giờ người kiểm tra bấm duyệt. Kết quả đến muộn có thể làm thay đổi thông tin hạn đang hiển thị; việc áp dụng phải qua kiểm tra nhiệm vụ và bằng chứng hiện có trước khi hành động.

Trong mẫu này:

- Khoảng được phép mở một lượt giao mới là trước hạn, tức `thời điểm mở lượt < hạn hiệu lực`, đồng thời phải đáp ứng lịch giao và quyền phân công.
- Tại đúng `D3 10:00`, không mở lượt mới theo cấu hình gốc.
- Nếu trước hạn đã có lượt giao hợp lệ đang thực hiện, không đồng thời phê duyệt xuất hoàn cho cùng kiện. Phải xử lý kết quả hoặc thu hồi nhiệm vụ và xác nhận vị trí giữ trước.
- Khi một lượt hợp lệ đang thực hiện kết thúc sau hạn, kết quả giao có bằng chứng vẫn phải được xác minh theo quy tắc dịch vụ. Không tự xóa POD chỉ để bảo toàn quyết định thời gian.
- Sau khi xác nhận thất bại và không còn khả năng giao tiếp, kiện được đưa vào xét điều kiện hoàn. Chỉ khi có đủ căn cứ và người có quyền duyệt mới lập kế hoạch hoàn.

Một doanh nghiệp có thể chọn quy tắc khác, chẳng hạn yêu cầu cả thời điểm hoàn tất giao trước hạn. Khi đó phải nêu rõ từ đầu, không áp cách hiểu ấy hồi tố cho ví dụ đang dùng.

### Cuộc hẹn không mặc nhiên là gia hạn

Khách đề nghị nhận tại `D3 15:00` trong khi hạn hiện tại là `D3 10:00`. Hệ thống cần trả kết quả “cần sửa đổi được duyệt”, không chỉ lưu lịch hẹn rồi tự tăng hạn. Hồ sơ gia hạn nên nêu kiện, hạn cũ, hạn mới, người có quyền phê duyệt, lý do, thời điểm hiệu lực và cách truyền chỉ dẫn xuống đơn vị đang giữ hàng.

Nếu chưa được duyệt, màn hình phải thể hiện rõ **đề nghị hẹn** chứ chưa phải **lịch được chấp nhận**. Người tiếp nhận cuộc gọi không nhất thiết có quyền thay đổi thỏa thuận.

## 6. Hết điều kiện giao không có nghĩa đã hoàn

Một luồng tối thiểu cần tách các mốc quyết định và vật lý:

```mermaid
flowchart TD
    A["Kiện còn mở sau một kết quả giao"] --> B["Kiểm số lượt và hạn hiệu lực"]
    B --> C{"Còn được giao tiếp?"}
    C -->|Có| D["Chấp nhận lịch và lập phân công mới"]
    D --> E["Thực hiện và xác minh kết quả từng kiện"]
    E --> F["Giao thành công có bằng chứng"]
    E --> A
    C -->|Không| G["Xác minh điều kiện chuyển hoàn"]
    G --> H{"Có nhiệm vụ hoặc bằng chứng xung đột?"}
    H -->|Có| I["Giữ quyết định, giao người xử lý"]
    I --> G
    H -->|Không| J["Phê duyệt phạm vi và đích hoàn"]
    J --> K["Bàn giao thực tế cho luồng hoàn"]
    K --> L["Vận chuyển hoàn và theo dõi nhận giữ"]
    L --> M["Xác nhận nhận hoàn hoặc ghi chênh lệch"]
```

Trong thực tế, cần đặt tên trạng thái sao cho người dùng không nhầm:

| Mốc | Điều đã được chứng minh | Điều chưa được phép suy |
| --- | --- | --- |
| Đủ điều kiện xem xét hoàn | Có một điều kiện chính sách cần ra quyết định | Hàng đã rời điểm phát hoặc chủ hàng đã nhận |
| Đề nghị hoàn | Có hồ sơ đề nghị, lý do và phạm vi | Người có quyền đã phê duyệt |
| Phê duyệt hoàn | Được phép tổ chức luồng hoàn theo chỉ dẫn | Kiện đã được bên vận chuyển hoàn nhận |
| Đã bàn giao hoàn | Bên nhận chặng hoàn xác nhận nhận đúng kiện | Đích hoàn đã nhận kiện |
| Đang vận chuyển hoàn | Có bằng chứng chặng và bên giữ theo hành trình | Đã hoàn tất về kho của chủ hàng |
| Đã nhận hoàn | Đích hoàn chấp nhận đúng phạm vi và tình trạng được ghi nhận | Mọi phí, COD hoặc khiếu nại liên quan đã quyết toán |

Nếu đích hoàn không nhận, phải giữ rõ bên đang giữ kiện và mở ngoại lệ tiếp nhận hoàn. Không biến trạng thái “đã gửi về” thành “đã hoàn” để đóng hồ sơ. Không tự bỏ hàng, tiêu hủy hoặc đổi đích ngoài thẩm quyền chỉ vì hết thời gian lưu; các tình huống đó cần quy trình và phê duyệt riêng.

## 7. Các ràng buộc để giao, lưu và hoàn không chạy ngược nhau

### 7.1. Điều kiện mở lượt tiếp theo

Trong một dịch vụ mẫu, tất cả điều kiện dưới đây cùng phải đúng:

- Kiện chưa có kết quả giao cuối hợp lệ, chưa được xác nhận nhận hoàn.
- Số lượt đã được công nhận nhỏ hơn giới hạn hiệu lực.
- Thời điểm mở lượt nằm trong khoảng được phép, có lịch và địa chỉ phù hợp.
- Không có nhiệm vụ giao hoặc hoàn khác còn hiệu lực xung đột cho kiện đó.
- Đơn vị thực hiện đã có chỉ dẫn được chấp nhận; kiện có thể được bàn giao cho người thực hiện theo quy trình.
- Không có hồ sơ chờ xác minh đang chặn quyết định tiếp theo.

Còn lượt nhưng hết hạn vẫn có thể không được giao tiếp; còn thời gian nhưng hết lượt cũng vậy. Không thay phép kiểm cả hai bằng việc chỉ xét điều kiện thuận tiện hơn.

### 7.2. Điều kiện duyệt hoàn

Cần xác minh ít nhất lý do hoàn phù hợp chính sách; tập kiện còn mở; lịch sử lượt đã được công nhận; hạn hiệu lực; chỉ dẫn và đích hoàn; nhiệm vụ đang chạy; vị trí và bên giữ; cùng các bằng chứng xung đột chưa xử lý.

Nếu thiết bị của người giao còn mất mạng và có khả năng đã giao thực tế, phải đưa kiện vào hàng đợi kiểm tra hoặc liên hệ xác minh theo quy trình nội bộ, không tự kết luận bằng chứng giao không tồn tại. Việc chờ này cần người chịu trách nhiệm và thời hạn xử lý, không phải trạng thái treo vô thời hạn.

### 7.3. Hủy hoặc đổi chỉ dẫn sau khi đã duyệt

Một quyết định “tiếp tục giao” được duyệt lúc kiện còn ở điểm phát khác với quyết định đến sau khi nhà thầu hoàn đã nhận hàng. Bước xử lý phải bám điểm kiểm soát thực tế:

- Trước bàn giao hoàn: có thể thu hồi kế hoạch nếu được phép, nhưng cần xác nhận các bên đã nhận bản chỉ dẫn mới và nhiệm vụ cũ hết hiệu lực.
- Sau bàn giao hoàn: không chỉ đổi một nhãn trạng thái. Cần phương án chuyển hướng hoặc bàn giao mới, được bên đang giữ và người có quyền chấp nhận.
- Sau khi nhận hoàn: một yêu cầu giao mới là nghiệp vụ tiếp theo theo thỏa thuận, không hồi sinh tùy tiện lần giao cũ.

Không ghi đè lịch sử duyệt và bàn giao. Sửa đổi cần liên kết hồ sơ gốc, phạm vi tác động và thời điểm hiệu lực.

## 8. Ví dụ hoàn chỉnh: hai kiện, hết lượt trước khi hết hạn lưu

### 8.1. Dữ kiện và cấu hình được chấp nhận

Đơn `DH-820`, vận đơn `VD-820` có hai kiện:

| Kiện | COD được phân bổ và chấp nhận | Phạm vi dịch vụ |
| --- | ---: | --- |
| `K-A` | 300.000 đồng | Được giao riêng từng kiện |
| `K-B` | 400.000 đồng | Được giao riêng từng kiện |
| Tổng | 700.000 đồng | Không thu COD của kiện chưa được khách nhận |

Cấu hình giả định `DV-L2/v1`:

- Tối đa **hai lần giao được công nhận cho từng kiện**, kể cả lượt thành công.
- Lượt gọi đặt lịch, lượt hủy do điều phối trước khi thực hiện và bản tin gửi lại không tính thêm.
- Lưu chờ giao lại **48 giờ trôi qua** từ thất bại đầu tiên được xác minh của từng kiện, cùng múi giờ UTC+07, không có tạm dừng hay gia hạn trong ca này.
- Đủ giới hạn lượt **hoặc** hết hạn lưu là điều kiện đưa kiện còn mở sang xét hoàn; không bắt buộc chờ cả hai cùng xảy ra.
- Không duyệt hoàn khi cùng kiện còn nhiệm vụ giao chưa được giải phóng hoặc bằng chứng kết quả chưa xác minh.
- Trưởng điểm phát được duyệt hoàn theo cấu hình; đích nhận hoàn là `KHO-CH`, đã có chỉ dẫn tiếp nhận.
- Phí dịch vụ thanh toán riêng, không tự khấu trừ COD và không có phí phát sinh được tính trong bài.

### 8.2. Nhật ký sự việc và thời điểm nhận dữ liệu

| Mã và thời điểm phát sinh | Phạm vi, diễn biến và căn cứ | Thời điểm nhận dữ liệu | Quyết định đúng |
| --- | --- | --- | --- |
| `EV-01`, D1 10:00 | `LG-01` thực hiện với A và B; người nhận vắng, đủ căn cứ theo quy trình | D1 10:05 | A và B mỗi kiện có một lượt; hạn gốc đều D3 10:00 |
| Gửi lại `EV-01` | Thiết bị gửi lại nguyên kết quả của cùng sự kiện | D1 11:00 | Không tăng lượt, không dời hạn |
| `CALL-02`, D1 16:00 | Khách đề nghị nhận A sáng D2, B chiều D2; điểm phát chấp nhận lịch trong hạn | D1 16:05 | Có lịch riêng, chưa tạo thêm kết quả thực hiện |
| `EV-02`, D2 09:30 | `LG-A-02` chỉ gồm A; khách nhận A, POD `POD-A`, thu `THU-A` 300.000 | D2 09:35 | A đủ hai lượt và đã giao; B vẫn chỉ có một lượt |
| `EV-03`, D2 15:00 | `LG-B-02` chỉ gồm B; người nhận vắng lần nữa, có bằng chứng | D2 16:00 sau mất mạng | B đủ hai lượt; còn thời gian lưu nhưng không còn lượt theo cấu hình |
| Gửi lại `EV-03` | Cùng mã sự kiện và cùng khoản kết quả | D2 16:05 | B vẫn có hai lượt, không thành ba |
| `RET-APP-01`, D2 16:20 | Kiểm đủ hồ sơ, không còn nhiệm vụ giao mở; trưởng điểm duyệt hoàn B về `KHO-CH` | D2 16:20 | Chỉ B được duyệt; chưa ghi đã bàn giao hoàn |
| Bản tin cũ của `LG-01` | Sự kiện khởi tạo lượt D1 vừa tới; thời điểm phát sinh vẫn thuộc D1 | D2 17:00 | Bổ sung lịch sử hợp lệ, không kéo A về đang giao hoặc mở lại lượt của B |
| `RET-HO-01`, D3 08:00 | Bên chặng hoàn xác nhận nhận B và bảng kê phù hợp | D3 08:05 | B đang trên luồng hoàn; đổi bên giữ theo xác nhận |
| `CASH-01`, D3 08:30 | Quỹ xác nhận thực nhận 290.000 từ khoản thu A 300.000 | D3 08:35 | Mở chênh lệch thiếu nộp 10.000; không đổi POD A hoặc coi B đã thu tiền |
| `RET-REC-01`, D4 11:00 | `KHO-CH` xác nhận nhận B, ghi tình trạng, không có chênh lệch trong ca này | D4 11:05 | B đã nhận hoàn; nghĩa vụ tiền của A còn theo hồ sơ riêng |

Ở thời điểm D2 15:30, máy chủ chưa có kết quả của `LG-B-02`. B vẫn gắn nhiệm vụ giao đang thực hiện/chờ xác nhận, không đủ cơ sở để chỉ dựa vào một màn hình cũ mà mở lượt thứ ba hoặc xuất hoàn. Đến D2 16:00, kết quả được xác minh, bộ đếm được tính lại theo các lượt hợp lệ và nhiệm vụ đã giải phóng; B đủ điều kiện xét hoàn do hết lượt.

### 8.3. Sản phẩm đầu ra tại các mốc chốt

**Phiếu kết quả tại D3 09:00**, dùng dữ liệu đã nhận và được xác minh tới mốc đó:

| Phạm vi | Số lượt được công nhận | Kết quả hàng | Phần việc còn mở | COD |
| --- | ---: | --- | --- | --- |
| A | 2 | Đã giao ở `LG-A-02` | Không giao lại hoặc hoàn A | Thực thu 300.000; quỹ nhận 290.000; thiếu nộp 10.000 |
| B | 2 | Đã bàn giao chặng hoàn, chưa nhận hoàn tại đích | Theo dõi B đến `KHO-CH` | Thực thu 0; 400.000 kế hoạch không phải tiền bị thiếu nộp |
| VD-820 | Không cộng 2 + 2 thành bốn lượt của một kiện | Kết quả hỗn hợp | A giao, B đang hoàn | Tổng thực thu 300.000; không phải 700.000 |
| DH-820 | Không dùng số lượt làm tiến độ thương mại | Phần A đã nhận, phần B chưa nhận | Xử lý thương mại phần B theo thỏa thuận ngoài phạm vi lượt giao | Không tự đánh dấu đã thanh toán đủ đơn |

**Sau D4 11:05**, B đổi sang đã nhận hoàn dựa trên `RET-REC-01`. Hồ sơ thiếu nộp 10.000 của A không tự đóng theo sự kiện này. Nếu sau đó người giao nộp bổ sung, phải có giao dịch bổ sung liên kết và quỹ xác nhận; không sửa `CASH-01` từ 290.000 thành 300.000 như thể không từng có chênh lệch.

Bộ quy tắc nghiệm thu tương ứng:

| Mã | Given – When – Then rút gọn |
| --- | --- |
| AC-01 | Khi `EV-01` được nhận hai lần với cùng định danh và nội dung, mỗi kiện chỉ có một lượt từ `LG-01`, hạn không đổi |
| AC-02 | Khi A được giao trong lượt chỉ gồm A, B không tăng bộ đếm và không kế thừa POD/tiền của A |
| AC-03 | Khi B có hai lượt được công nhận nhưng chưa hết 48 giờ, B vẫn được đưa vào xét hoàn theo điều kiện “hoặc” đã chốt |
| AC-04 | Khi kết quả B chưa về và nhiệm vụ còn mở, không tạo một nhiệm vụ giao/hoàn xung đột chỉ vì bảng theo dõi chưa cập nhật |
| AC-05 | Khi duyệt `RET-APP-01`, chỉ kiện B thuộc phạm vi; A bị loại vì đã có kết quả giao hợp lệ |
| AC-06 | Khi có duyệt hoàn nhưng chưa có nhận chặng, trạng thái chưa được coi là đã bàn giao hoặc đã nhận hoàn |
| AC-07 | Khi đến đúng D3 10:00 mà một kiện khác chưa gia hạn, không mở lượt mới theo hạn gốc; vẫn phải kiểm tra nhiệm vụ đang thực hiện trước khi quyết định hoàn |
| AC-08 | Khi bản tin D1 tới sau kết quả D2, hệ thống giữ lịch sử nhưng không hạ kết quả đã được chứng minh |
| AC-09 | Khi quỹ nhận 290.000 từ khoản thu 300.000 của A, chênh lệch là 10.000; phần 400.000 của B chưa thu không cộng vào thiếu nộp |
| AC-10 | Khi `KHO-CH` nhận hoàn B, có thể chốt mốc hàng của B nhưng không tự quyết toán COD hoặc phí của toàn vận đơn |

### 8.4. Vì sao cần thiết kế như vậy?

1. **Tính theo đúng phạm vi kiện:** một đơn có thể giao tách. Bộ đếm và quyết định chỉ có ý nghĩa khi nối với tập kiện đã thực hiện, tránh làm cạn lượt của phần hàng chưa được mang đi.
2. **Giữ hai điều kiện độc lập:** giới hạn lượt bảo vệ phạm vi công việc; thời gian lưu giới hạn khoảng chờ. Điều kiện “hoặc” hay “và” phải do thỏa thuận quy định, không chọn theo cảm tính khi phát sinh ca khó.
3. **Tách quyết định khỏi bằng chứng vật lý:** duyệt hoàn không thay cho nhận bàn giao. Điều này chỉ ra ai đang giữ hàng tại mỗi giai đoạn và tránh đồng thời giao xuôi/giao hoàn.
4. **Tách hàng, tiền và dữ liệu đến muộn:** POD, sự kiện thu, quỹ nhận và nhận hoàn chứng minh các việc khác nhau. Giữ chúng riêng giúp không chữa số bằng cách sửa trạng thái hàng.

### 8.5. Biến thể độc lập: khách hẹn sau hạn gốc

Không cộng biến thể này vào dòng sự kiện chính. Một kiện khác `K-C` mới có một lượt thất bại tại D1 10:00 và hạn gốc D3 10:00. Khách muốn nhận D3 15:00. Nếu người có quyền duyệt gia hạn tới D3 18:00 trước khi mở lượt mới, lưu được phiên bản sửa đổi và điểm phát xác nhận nhận chỉ dẫn, có thể lập lượt theo thời hạn mới.

Nếu chỉ có ghi chú cuộc gọi mà chưa duyệt, hạn vẫn là D3 10:00. Nếu kiện đã được chặng hoàn nhận trước khi yêu cầu được duyệt, phải xử lý theo điểm kiểm soát sau bàn giao; không hồi tố một lịch hẹn để giả định kiện vẫn còn ở điểm phát. Mục tiêu là giữ nhất quán giữa chỉ dẫn, vị trí thực tế và người có quyền quyết định.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Cộng lượt từ mỗi lần quét hoặc gửi lại | Kiện hết lượt giả, bị hoàn sớm | Dùng định danh lần giao và sự kiện; chỉ tính kết quả được công nhận trong đúng phạm vi |
| Một kiện giao lần hai làm mọi kiện trên vận đơn tăng theo | Kiện chưa thực hiện bị mất cơ hội giao | Có chi tiết kiện của từng lần giao; kiểm bộ đếm ở cấp đã thỏa thuận |
| Gộp mọi lý do vào “khách không nhận” | Không biết cần sửa địa chỉ, xử lý nội bộ hay xin hoàn; thống kê lệch | Dùng mã lý do có quy tắc tính lượt và bằng chứng riêng |
| Hiểu “hai ngày lưu” mà không có mốc/lịch | Điểm phát và chăm sóc khách báo hạn khác nhau | Chốt sự kiện gốc, đơn vị thời gian, múi giờ, lịch và biên trước/đúng/sau hạn |
| Lưu hẹn khách là tự gia hạn | Đơn vị giữ hàng và bộ phận chăm sóc áp hai chỉ dẫn mâu thuẫn | Phân biệt đề nghị với chấp nhận; gia hạn phải có quyền, hiệu lực và xác nhận tiếp nhận |
| Đến hạn là đổi thẳng sang “đã hoàn” | Mất theo dõi kiện đang ở người giao hoặc điểm phát | Tách xét điều kiện, phê duyệt, bàn giao hoàn và nhận hoàn |
| Lấy bản tin nhận sau cùng làm trạng thái cuối | Kết quả đã giao bị lùi hoặc hoàn kiện đã nhận | Đối chiếu thời điểm phát sinh, quan hệ sự kiện và bằng chứng; giữ trường hợp xung đột để xác minh |
| Hoàn một kiện thì đóng luôn tiền của cả vận đơn | Thiếu nộp hoặc thu trùng bị che khuất | Đối chiếu khoản thu theo POD/kiện/lần giao và bảng kê quỹ; kết thúc hàng không thay kết thúc tiền |

## Bài thực hành

Các bài độc lập, không cộng dữ kiện vào ví dụ chính. Đầu ra nên gồm quyết định theo kiện, căn cứ, số lượt, hạn và phần việc cần xác minh.

### Bài 1 — Đếm lượt, không đếm bản tin

Dịch vụ tính lượt theo từng kiện, tối đa hai lượt. `LG-01` thực hiện với A và B, cả hai vắng người nhận, đủ bằng chứng. Kết quả của lượt này được gửi lên hai lần cùng `eventId`. Sau đó `LG-A-02` chỉ thực hiện với A và giao thành công. Nhân viên gọi cho khách ba cuộc để hẹn B nhưng chưa mang B đi lần nữa.

**Yêu cầu:** lập bảng số lượt A/B, kết quả và khả năng giao tiếp. Chỉ ra dữ kiện còn thiếu nếu muốn quyết định B đủ điều kiện giao lần nữa; giải thích vì sao không thể kết luận B hết lượt.

### Bài 2 — Hẹn sau hạn và quyền sửa đổi

Kiện C có thất bại đầu tiên lúc D1 14:00. Dịch vụ lưu 48 giờ liên tục, không có tạm dừng, chỉ được mở lượt mới trước hạn hiệu lực. C còn một lượt. Lúc D3 09:00 khách đề nghị nhận D3 16:00. Nhân viên chăm sóc ghi chú “đã hẹn” nhưng không có quyền duyệt gia hạn. Tới D3 14:00 chưa có bản duyệt mới và không có lượt đang thực hiện.

**Yêu cầu:** xác định hạn gốc, nêu trạng thái chính xác của đề nghị, quyết định mở lượt tại D3 14:00 và hồ sơ cần có để chấp nhận một lịch sau hạn. Không tự chuyển C thành đã hoàn.

### Bài 3 — Bằng chứng đến muộn và lệnh hoàn

Kiện D có nhiệm vụ `LG-D-02` đang thực hiện. Người giao tạm mất mạng. Lúc 15:00, bộ phận điểm phát mở đề nghị hoàn vì màn hình đang hiện một lượt thất bại trước đó và hạn đã tới. Lúc 15:20, hệ thống nhận POD cùng khoản thu 250.000 đồng của `LG-D-02`, thời điểm phát sinh 14:50; chưa có bàn giao D sang chặng hoàn. Quỹ mới xác nhận nhận 240.000 đồng.

**Yêu cầu:** liệt kê những điều cần xác minh trước khi công nhận POD; đề xuất cách xử lý đề nghị hoàn nếu POD hợp lệ; tính chênh lệch tiền; chỉ ra những trạng thái không được tự sửa để làm số tiền khớp.

### Bài 4 — Gia hạn có thẩm quyền sau hai điểm kiểm soát khác nhau

Đây là ca độc lập. Dịch vụ tính tối đa hai lượt cho từng kiện, lưu 24 giờ liên tục từ thất bại đầu tiên; chỉ mở lượt mới trước hạn có hiệu lực. Không có tạm dừng. Hai kiện E và F đều chưa giao được, cùng múi giờ UTC+07:

| Kiện | Thất bại được xác minh | Thay đổi hoặc vị trí thực tế |
| --- | --- | --- |
| E | Lượt 1: D1 09:00; lượt 2: D1 16:00 | Hoàn đã được duyệt sau lượt 2; nhà thầu chặng hoàn xác nhận nhận E lúc D2 08:00. D2 09:30 khách xin giao D2 15:00; nhân viên chăm sóc chỉ ghi chú, không có quyền gia hạn hoặc đổi hướng |
| F | Chỉ lượt 1: D1 10:00 | Trưởng điểm có quyền duyệt gia hạn F tới D2 18:00 lúc D2 09:00, có hiệu lực ngay; điểm phát đã xác nhận nhận chỉ dẫn. F vẫn ở điểm phát, không còn nhiệm vụ hay hồ sơ xung đột; lịch D2 15:00 và quyền phân công đều phù hợp |

**Yêu cầu:** tại mốc D2 10:00, lập bảng cho E/F gồm số lượt đã dùng, hạn gốc, hạn được phép dùng, bên đang giữ và quyết định về đề nghị giao D2 15:00. Nêu đường xử lý nếu muốn đổi hướng E sau bàn giao; không giả định nhà thầu tự trả kiện. Viết hai tiêu chí nghiệm thu ngắn cho việc áp dụng gia hạn đúng kiện và ngăn nhiệm vụ xung đột.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. **Bài 1 — Bộ đếm theo phạm vi:** A có hai lượt và đã giao; B có một lượt. Bản tin lặp và ba cuộc gọi không tạo lượt mới vì không phải một lần thực hiện giao độc lập được công nhận. A không cần giao tiếp. Để quyết định giao B, cần kiểm hạn hiệu lực, lịch, nơi giữ, chỉ dẫn, quyền phân công và nhiệm vụ/xung đột còn mở. Chỉ còn lượt không bảo đảm còn đủ mọi điều kiện giao.
2. **Bài 2 — Hẹn không phải gia hạn:** hạn gốc là D3 14:00; đề nghị nhận 16:00 đang chờ chấp nhận có thẩm quyền. Tại đúng hạn không được mở lượt mới theo cấu hình gốc. Hồ sơ gia hạn cần phạm vi C, hạn cũ/mới, căn cứ, người duyệt và hiệu lực; đồng thời xác nhận chỉ dẫn đã tới bên giữ và chưa xung đột với bước hoàn thực tế. Khi chưa có bằng chứng nhận hoàn, không ghi C đã hoàn chỉ vì đồng hồ hết hạn.
3. **Bài 3 — Tách hàng và tiền:** kiểm đúng kiện, lần giao còn hiệu lực, người nhận/phạm vi được xác nhận, thời điểm và độ tin cậy của chứng cứ, tính duy nhất của sự kiện, quyền ghi kết quả, khoản thu liên kết và thông tin xung đột. Nếu POD hợp lệ, giữ kết quả giao D và thu hồi/đóng đề nghị hoàn theo quy trình vì chưa bàn giao hoàn; không đưa D vào lô hoàn. Chênh lệch thiếu nộp là 250.000 − 240.000 = **10.000 đồng**. Không giảm khoản khách đã trả, xóa POD, tạo khoản thu mới hoặc giả định quỹ đã nhận đủ để cân sổ, vì các thao tác ấy làm sai bằng chứng thực tế.
4. **Bài 4 — Áp dụng thay đổi theo điểm kiểm soát:** bảng quyết định tại D2 10:00 như sau:

| Kiện | Lượt đã dùng | Hạn gốc | Hạn có căn cứ áp dụng | Bên đang giữ | Quyết định với lịch D2 15:00 |
| --- | ---: | --- | --- | --- | --- |
| E | 2 | D2 09:00 | Vẫn D2 09:00; ghi chú không tạo gia hạn | Nhà thầu chặng hoàn, theo xác nhận D2 08:00 | Không mở lượt giao tại điểm phát. E đã hết lượt và đã bàn giao hoàn; đề nghị mới chờ xử lý sau bàn giao |
| F | 1 | D2 10:00 | D2 18:00, theo bản gia hạn có quyền và hiệu lực | Điểm phát | Có thể phân công một lượt còn lại cho D2 15:00 theo dữ kiện đề, không ghi giao thành công trước khi thực hiện |

Đổi hướng E cần người có quyền phê duyệt phương án theo vị trí hiện tại, nhà thầu xác nhận tiếp nhận chỉ dẫn, thu hồi/điều chỉnh nhiệm vụ hoàn cũ và bằng chứng chuyển giữ nếu có. Cũng phải chốt quyền giao thêm vì gia hạn thời gian riêng lẻ không tự cấp lượt thứ ba. Không hồi tố rằng E chưa từng xuất hoàn.

Hai tiêu chí nghiệm thu:

- **Given** gia hạn chỉ ghi phạm vi F và còn hiệu lực, **When** phân công giao D2 15:00, **Then** dùng hạn D2 18:00 cho F, không áp sang E và không tăng bộ đếm khi mới lập kế hoạch.
- **Given** E đã được nhà thầu nhận hoàn, **When** chỉ có ghi chú khách xin giao lại, **Then** chặn tạo nhiệm vụ giao xung đột, giữ bên giữ hiện tại và mở yêu cầu đổi chỉ dẫn có người xử lý.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “tối đa hai lượt” không đồng nghĩa doanh nghiệp luôn phải thực hiện đủ hai lượt, và cũng không phải quyền tùy ý bỏ lượt còn lại?
2. Tại sao số bản tin, số POD và số cuộc gọi đều không thể dùng trực tiếp làm số lần giao?
3. Nếu bộ đếm chưa hết nhưng thời gian lưu đã hết, hai điều kiện phải được kết hợp như thế nào trước khi mở lượt mới?
4. Một bản gia hạn thời gian có tự tăng giới hạn lượt không? Cần lưu gì để tránh người vận hành suy diễn?
5. Tại sao phê duyệt hoàn, bàn giao hoàn và nhận hoàn phải là các mốc khác nhau?
6. Kiện đã được xác nhận nhận hoàn có làm hồ sơ COD thiếu nộp của một kiện khác trong cùng vận đơn tự đóng không? Vì sao?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Giới hạn khác cam kết:** giới hạn đặt trần số lượt; dịch vụ có thể cho phép xét hoàn sớm vì một lý do cụ thể. Nếu dịch vụ còn cam kết giao lại và chưa có điều kiện loại trừ, không được tùy ý bỏ lượt. Phải đọc cả điều kiện công nhận lượt lẫn điều kiện kết thúc dịch vụ đã chấp nhận.
2. **Một việc có nhiều dấu vết:** cùng một lần giao có thể có nhiều tệp POD, bản gửi lại và cuộc gọi hỗ trợ. Chỉ lần thực hiện có định danh, phạm vi kiện, kết quả và bằng chứng đủ điều kiện mới làm căn cứ tính lượt theo thỏa thuận.
3. **Kiểm đồng thời điều kiện cho phép giao:** còn lượt chỉ thỏa một điều kiện. Nếu chính sách yêu cầu còn trong thời hạn thì phải có gia hạn hợp lệ hoặc xử lý hết khả năng giao theo quy trình; không mở lượt chỉ vì bộ đếm còn chỗ. Việc xét hoàn còn phải kiểm nhiệm vụ đang chạy và bằng chứng xung đột.
4. **Không tự tăng lượt:** thời hạn và số lượt là hai ràng buộc độc lập. Hồ sơ sửa đổi phải ghi rõ trường thay đổi, phạm vi kiện, giá trị cũ/mới, người duyệt và hiệu lực; giới hạn lượt giữ nguyên nếu không có sửa đổi được chấp thuận riêng.
5. **Quyết định không thay thế di chuyển thực tế:** phê duyệt cho phép tổ chức hoàn; nhận chặng xác nhận bên giữ đã đổi; nhận hoàn chứng minh đích đã chấp nhận kiện. Gộp các mốc sẽ làm mất đầu mối giữ hàng và có thể đóng hồ sơ khi kiện còn trên mạng.
6. **Không:** bằng chứng nhận hoàn chỉ kết thúc phần hàng trong phạm vi của nó. Thiếu nộp phải được đối chiếu theo khoản thu và bảng kê thực nhận; chỉ giao dịch bổ sung hoặc cách xử lý được chấp thuận có căn cứ mới giải quyết chênh lệch, không phải một trạng thái tổng của vận đơn.

</details>

## Checklist nghiệm thu

- [ ] Xác định rõ giới hạn áp dụng ở cấp kiện hay cấp khác; mỗi lượt có tập kiện thực hiện được tra cứu.
- [ ] Phân biệt giới hạn tối đa với số lượt được cam kết, kèm các lý do được phép kết thúc sớm.
- [ ] Mỗi loại kết quả có quy tắc tính lượt và bằng chứng đủ để công nhận hoặc chuyển chờ xác minh.
- [ ] Gửi lại cùng sự kiện không tăng bộ đếm, không tạo thêm khoản thu và không dời mốc hạn gốc.
- [ ] Hạn lưu có sự kiện bắt đầu, đơn vị thời gian, múi giờ và ví dụ trước/đúng/sau hạn.
- [ ] Gia hạn ghi đúng phạm vi, quyền duyệt, hiệu lực và xác nhận nhận chỉ dẫn; ghi chú hẹn chưa duyệt không được dùng làm hạn mới.
- [ ] Kiện còn lượt chỉ được giao tiếp khi đồng thời thỏa thời hạn, lịch phục vụ, vị trí và quyền phân công.
- [ ] Quyết định hoàn kiểm nhiệm vụ đang chạy và dữ liệu có thể đến muộn; trường hợp chờ xác minh có người xử lý.
- [ ] Phê duyệt, bàn giao hoàn và nhận hoàn có chứng từ riêng; đổi hướng sau bàn giao không xóa lịch sử nhận giữ.
- [ ] Kết quả giao hoặc nhận hoàn không tự đóng COD; khoản thực thu, thực nộp và chênh lệch còn truy được theo kiện/lần giao.

## 9. Ghi nhớ khi nghiệm thu thỏa thuận

Một thỏa thuận đủ dùng phải trả lời được **lượt nào được tính, tính cho kiện nào, còn bao lâu, ai được đổi điều kiện, bằng chứng nào chặn hoặc cho phép hoàn, và ai đang giữ hàng ở bước hiện tại**. Bộ đếm cần có căn cứ; đồng hồ cần có mốc; chuyển hoàn cần có chỉ dẫn và xác nhận thực tế.

Trong ca giao một phần, kết quả tổng hợp của vận đơn không được che khuất quyết định riêng của từng kiện. Khi dữ liệu trùng, đến muộn hoặc mất mạng, cần giải quyết hiệu lực bằng chứng trước khi thực hiện hành động xung đột. Và dù hàng đã giao hoặc đã nhận hoàn, tiền thu hộ vẫn phải theo được từng khoản thu, bảng kê nộp và chênh lệch còn mở.

## Tài liệu tham khảo

- [UPS Việt Nam — UPS InfoNotice](https://www.ups.com/vn/en/support/tracking-support/where-is-my-package/how-to-use-infonotice): tham khảo cách một nhà cung cấp mô tả thông tin sau lần giao chưa thành công và bước tiếp theo. Phạm vi và điều kiện của dịch vụ cụ thể phải được kiểm tra riêng; không dùng để suy giới hạn hai lượt hoặc 48 giờ trong bài.
- [GS1 — EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tra cứu các trường mô tả đối tượng và thời điểm sự kiện/thời điểm được kho dữ liệu ghi nhận, hữu ích khi phân tích kết quả đồng bộ muộn. Chuẩn dữ liệu không tự quyết định điều kiện tính lượt hay phê duyệt hoàn.
- [GS1 — What is Electronic Product Code Information Services (EPCIS)?](https://support.gs1.org/support/solutions/articles/43000755325-what-is-electronic-product-code-information-services-epcis-): tham khảo cách nhìn sự kiện về đối tượng trong chuỗi cung ứng; dùng để đối chiếu vai trò của dấu vết thực tế, không coi là nguồn ban hành chính sách COD của tình huống.
