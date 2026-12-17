# Hủy đơn sau khi đã lấy và trả hàng về tồn khả dụng

> Trọng tâm bài học là kiểm soát hủy sau lấy hàng từ lúc chặn xuất, thu hồi đến khi lượng hàng đủ điều kiện cấp lại. Nguyên tắc cốt lõi: chấm dứt nhu cầu không chứng minh hàng đã quay về tồn khả dụng; chỉ mở đúng lượng có bằng chứng nhận, chất lượng, vị trí và phân bổ hợp lệ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định ranh giới giữa yêu cầu hủy, hủy được chấp nhận, dừng xuất và hoàn tất thu hồi hàng đã lấy.
- Mô tả trạng thái hàng, chứng từ và người chịu trách nhiệm trong từng lần chuyển giao.
- Lập quy tắc trả tồn không cộng trùng và không làm mất các giữ chỗ hợp lệ.
- Phân tích quét trùng, cập nhật sai thứ tự, mất kết nối, thiếu hàng hoặc hàng hỏng khi hoàn tác lấy.
- Viết tiêu chí nghiệm thu có thể kiểm tra bằng nhật ký quét, lịch sử tồn và bằng chứng bàn giao.

## Hủy nhu cầu không đồng nghĩa hàng đã sẵn sàng bán lại

Sau khi nhân viên kho lấy hàng, một yêu cầu hủy có thể đến từ khách hàng, bộ phận chăm sóc khách hàng hoặc hệ thống bán hàng. Nhìn trên màn hình, thao tác có vẻ chỉ là đổi trạng thái đơn. Trong kho, hàng có thể đang nằm trên xe lấy hàng, trong khay chờ đóng gói, trong kiện đã niêm phong hoặc đã được bàn giao cho đơn vị vận chuyển. Nếu giải phóng tồn quá sớm, đơn mới có thể được cấp chính những sản phẩm mà kho chưa tìm thấy hoặc không còn đủ điều kiện xuất.

Vấn đề nghiệp vụ cần giải quyết là **chấm dứt đúng phần nhu cầu được phép hủy, chặn xuất tiếp, thu hồi đúng hàng và chỉ mở lại lượng thực sự có thể cấp cho nhu cầu khác**. Bốn việc này có quan hệ nhưng không phải một thao tác duy nhất.

Trong bài này, “hủy” bao gồm hủy toàn bộ hoặc hủy một phần số lượng của đơn xuất kho. “Trả về tồn khả dụng” là kết quả sau đối soát nội bộ kho, không mặc nhiên là luồng khách hàng trả hàng sau giao. Những nhánh đã bàn giao vận chuyển phải được tách ra để không dùng thao tác hoàn tác lấy hàng thay cho quy trình thu hồi ngoài kho.

## Những đối tượng phải phân biệt

| Đối tượng | Câu hỏi nó trả lời | Khi hủy sau lấy hàng cần lưu ý |
|---|---|---|
| Đơn hàng | Khách yêu cầu mua hoặc nhận gì, số lượng bao nhiêu? | Có thể chỉ hủy một dòng hoặc một phần số lượng, không đóng cả đơn còn nhu cầu hợp lệ. |
| Dòng phân bổ/giữ chỗ | Lượng tồn nào đang được dành cho nhu cầu nào? | Giải phóng đúng phần hủy; không giải phóng phần giữ chỗ của đơn khác. |
| Nhiệm vụ lấy hàng | Ai lấy SKU nào, ở đâu, bao nhiêu? | Cần dừng phần chưa làm và xác nhận phần đã thực hiện, kể cả cập nhật đang nằm trên thiết bị ngoại tuyến. |
| Khay, thùng hoặc kiện hàng | Các vật phẩm nào đang được chứa và quản lý cùng nhau? | Hủy đơn không làm vật phẩm tự biến mất khỏi kiện đã đóng. Phải kiểm soát mở kiện, tách hàng, đóng lại. |
| Vận đơn | Một chỉ dẫn/chứng từ vận chuyển gắn với lô hàng gửi đi | Hủy hoặc vô hiệu nhãn vận chuyển không chứng minh hàng đã quay lại kho. |
| Lần giao | Một lần thực hiện giao nhận ngoài hiện trường | Nếu đã phát sinh, kết quả lần giao và bằng chứng giao hàng phải được giữ nguyên tính lịch sử. |
| Phiếu thu hồi sau lấy | Hàng nào phải thu về, từ ai, về đâu, theo lý do nào? | Là cơ sở theo dõi lượng chờ trả và trách nhiệm, không thay cho xác nhận nhận thực tế. |
| Giao dịch điều chuyển nội bộ | Hàng thực tế chuyển giữa những vị trí/trạng thái nào? | Phải có nguồn, đích, lượng và liên kết với phiếu thu hồi; không ghi như nhập mua mới. |

Ví dụ, đơn O-241 có 24 quyển sổ. Kho đã lấy đủ và đặt trong hai khay. Yêu cầu hủy 10 quyển không đồng nghĩa hủy hai khay, hủy mọi vận đơn liên quan hoặc xóa nhiệm vụ lấy đã hoàn thành. Đơn vẫn còn nhu cầu 14 quyển. Nếu hai khay còn chứa hàng của đơn khác, chỉ những đơn vị hàng thuộc phạm vi hủy được chuyển sang luồng thu hồi.

### Khóa nhận diện một lượng hàng

Chỉ lưu mã SKU và số lượng thường chưa đủ. Tùy mặt hàng, một lượng hàng phải được xác định theo:

`chủ sở hữu + kho + SKU + đơn vị tính + lô/hạn dùng/serial + trạng thái chất lượng + vị trí/đơn vị chứa`

Không phải hệ thống nào cũng dùng tất cả chiều này, nhưng các chiều có ảnh hưởng đến cấp hàng phải được giữ khi hoàn tác. Hai lô cùng SKU không tự thay thế nhau nếu đơn gốc có ràng buộc lô. Một thùng 12 sản phẩm không được cộng như 12 thùng. Hàng thuộc chủ hàng A không trở thành khả dụng cho chủ hàng B chỉ vì cùng mã hiển thị.

Đối với hàng serial, danh sách serial là bằng chứng định danh; tổng số lượng bằng nhau không đủ để chứng minh trả đúng hàng. Với hàng theo lô, có thể kiểm đếm theo lượng nhưng vẫn phải kiểm tra lô và điều kiện bảo quản.

## Xác định điểm chặn trước khi thiết kế hoàn tác

Thời điểm nhận yêu cầu hủy không đủ để quyết định cách xử lý. Cần biết tiến độ thực tế, các tác vụ đang hoạt động và bên đang giữ hàng. Một đơn có thể đồng thời có dòng chưa lấy, dòng đã lấy và dòng đã giao; quyết định phải ở mức phạm vi có thể kiểm soát, không chỉ ở trạng thái chung của đơn.

| Điểm phát hiện yêu cầu hủy | Xử lý phần việc kho | Điều kiện để mở tồn | Không được làm |
|---|---|---|---|
| Chưa phân công hoặc chưa bắt đầu lấy | Dừng nhiệm vụ, giải phóng đúng giữ chỗ được phép hủy | Không còn công việc có thể lấy cùng lượng; tồn hiện hữu vẫn đủ điều kiện cấp | Tạo thêm phiếu nhập để “trả” hàng chưa rời vị trí |
| Nhân viên đang lấy, mới xác nhận một phần | Chặn lấy tiếp; thu xác nhận phần đã lấy và phần chưa lấy | Phần chưa lấy giải phóng sau khi chặn được tác vụ; phần đã lấy theo luồng trả thực tế | Coi mọi lượng trong nhiệm vụ là chưa lấy vì trạng thái tổng còn “đang xử lý” |
| Đã lấy, đang ở khu chờ đóng gói | Tách đúng hàng, xác nhận giao nhận với người đang giữ | Nhận đủ tại vị trí hợp lệ, đạt chất lượng và gỡ đúng giữ chỗ/khóa | Cộng tồn ngay khi phát hành yêu cầu thu hồi |
| Đã đóng kiện, chưa bàn giao vận chuyển | Khóa xuất, kiểm soát mở kiện; cập nhật thành phần kiện và chứng từ còn hiệu lực | Tương tự hàng đã lấy; phần giữ lại phải được đóng lại và khớp nhãn | Chỉ hủy nhãn mà để kiện nguyên trên làn xuất |
| Đã bàn giao cho bên vận chuyển | Chuyển sang yêu cầu chặn giao/thu hồi theo chính sách đã được phê duyệt | Chỉ khi có hàng được nhận lại và qua kiểm tra tương ứng | Hoàn tác lấy hàng như thể hàng vẫn nằm trong kho |
| Đã giao một phần hoặc toàn bộ | Xử lý theo phạm vi còn có thể hủy, trả hàng và đối soát giao nhận | Theo kết quả nhận trả thực tế, không theo nút hủy đơn | Xóa bằng chứng giao, tự đảo doanh thu hoặc tiền COD chỉ bằng thay đổi tồn |

“Chặn được tác vụ” không có nghĩa hệ thống vừa gửi một thông báo. Nếu thiết bị lấy hàng đang ngoại tuyến, người quản lý chưa chắc biết nhân viên đã lấy thêm bao nhiêu. Trong khoảng chưa xác nhận, lượng có khả năng bị lấy phải được giữ ở trạng thái không thể cấp lại, hoặc được bảo vệ bằng một cơ chế kiểm soát tương đương đã được kho chấp thuận.

### Ba câu hỏi ở cổng chấp nhận hủy

1. **Có được phép hủy không?** Chính sách theo khách hàng, loại hàng, công đoạn, thời điểm và quyền phê duyệt là gì?
2. **Đã ngăn xuất tiếp được chưa?** Nhiệm vụ lấy, đóng gói, in nhãn, gom chuyến và bàn giao nào cần dừng?
3. **Ai đang giữ lượng đã lấy?** Phải chỉ ra người/vị trí/đơn vị chứa để giao nhiệm vụ thu hồi và xác định trách nhiệm nếu thiếu.

Nếu câu trả lời thứ ba chưa rõ, yêu cầu hủy có thể đã được tiếp nhận về mặt dịch vụ nhưng thu hồi vẫn phải ở trạng thái chờ xác minh. Không nên đưa ra trạng thái “đã trả tồn” để che một ngoại lệ chưa giải quyết.

## Dùng nhiều trục trạng thái thay vì một nhãn “đã hủy”

Một nhãn duy nhất dễ trộn lẫn kết quả thương mại với kết quả vận hành. Mô hình dưới đây là gợi ý phân tích, không phải bộ mã bắt buộc cho mọi WMS.

| Trục | Các trạng thái ví dụ | Ý nghĩa kiểm soát |
|---|---|---|
| Yêu cầu hủy | Đã nhận → Đang xác minh → Chấp nhận/Từ chối/Chấp nhận một phần | Ghi quyết định và phạm vi nhu cầu được chấm dứt |
| Nhiệm vụ xuất | Đang chạy → Yêu cầu dừng → Đã dừng/Đã hoàn thành/Chưa xác định | Xác nhận có còn tác vụ nào có thể lấy hoặc xuất lượng này không |
| Thu hồi hàng đã lấy | Chờ giao trả → Đang chuyển → Đã nhận một phần/Đã nhận đủ → Đã đối soát | Theo dõi hàng và trách nhiệm theo từng lượng |
| Trạng thái tồn | Giữ cho đơn → Chờ trả → Chờ kiểm tra → Khả dụng/Cách ly/Chờ xử lý chênh lệch | Quyết định lượng nào được cấp tiếp |
| Chứng từ vận chuyển | Chưa tạo/Đang hiệu lực/Đã vô hiệu/Đã bàn giao | Chặn sử dụng nhãn hoặc bảng kê cũ, nhưng không thay bằng chứng vật lý |

Nên biểu diễn lượng theo từng kết quả thay vì ép cả dòng hàng vào một trạng thái. Ví dụ: yêu cầu thu hồi 10; đã nhận tốt 8; đã nhận cách ly 1; còn thiếu 1. Tổng đã nhận là 9, tồn khả dụng tăng tối đa 8, phiếu chưa thể “đã nhận đủ”.

### Điều kiện kết thúc phải tách bạch

- **Kết thúc xử lý yêu cầu hủy:** quyết định và phạm vi hủy đã được ghi nhận, các bên liên quan nhận đúng kết quả.
- **Kết thúc thu hồi:** lượng phải thu về đã được nhận hoặc mọi chênh lệch đã được xử lý bằng quyết định có thẩm quyền.
- **Hoàn tất trả tồn khả dụng:** lượng đủ điều kiện đã được ghi đúng vị trí/trạng thái và không còn giữ chỗ hoặc khóa không phù hợp.
- **Hoàn tất ngoại lệ tài chính, nếu có:** hoàn tiền, phí vận chuyển, COD hoặc các điều chỉnh liên quan đã có quy trình đối soát riêng.

Một đơn được phép ngừng xuất có thể vẫn còn phiếu thu hồi mở. Ngược lại, nhận đủ hàng không có nghĩa khách hàng đã được hoàn tiền. Giao diện cần cho thấy sự khác biệt để bộ phận dịch vụ không đưa ra cam kết sai.

## Luồng thu hồi có kiểm soát trong kho

```mermaid
flowchart TD
    A["Nhận yêu cầu và phạm vi hủy"] --> B["Xác minh quyền hủy và tiến độ thực tế"]
    B --> C{"Đã bàn giao ra ngoài kho?"}
    C -- Có --> D["Chuyển nhánh chặn giao hoặc thu hồi ngoài kho"]
    C -- Chưa --> E["Khóa xuất và dừng phần việc liên quan"]
    E --> F["Chốt lượng chưa lấy và lượng đã lấy"]
    F --> G["Giải phóng phần chưa lấy nếu đủ điều kiện"]
    F --> H["Lập phiếu thu hồi phần đã lấy"]
    H --> I["Bàn giao có quét nguồn và lượng thực tế"]
    I --> J["Nhận hàng và kiểm tra định danh, tình trạng"]
    J --> K{"Đủ điều kiện cấp lại?"}
    K -- Có --> L["Ghi nhận vào vị trí hợp lệ và mở khả dụng"]
    K -- Không --> M["Cách ly hoặc giữ chờ xử lý"]
    L --> N["Đối soát lượng và đóng phần đã hoàn tất"]
    M --> N
```

### Bước 1. Tiếp nhận có phạm vi và phiên bản

Yêu cầu phải nêu được đơn, dòng, lượng muốn hủy, đơn vị tính và lý do. Nếu người gửi yêu cầu hủy toàn bộ, hệ thống vẫn phải xác định những phần đã xuất hoặc đã giao để phản hồi phần được chấp nhận. Mã yêu cầu hủy giúp nhận biết việc gửi lại cùng yêu cầu, khác với một yêu cầu hủy bổ sung.

Lưu trạng thái/phiên bản đơn mà quyết định dựa vào. Nếu kho vừa xác nhận lấy thêm trong lúc bộ phận dịch vụ chấp nhận hủy, hệ thống không được âm thầm dùng hai ảnh chụp tiến độ khác nhau để cùng giải phóng một lượng.

### Bước 2. Khóa đường xuất và xác nhận dừng

Tạm ngăn phân công, lấy thêm, đóng gói hoặc bàn giao phần liên quan. Cơ chế khóa phải được áp dụng đúng mức: khóa cả kiện khi cần mở kiện để tách hàng; không vô cớ khóa mọi đơn trên cùng một xe nếu có thể tách an toàn.

Người đang giữ hàng cần thấy chỉ dẫn hành động: giữ khay ở đâu, giao cho ai, không đặt lại lên làn xuất. Ghi nhận xác nhận dừng của nhiệm vụ và xử lý cập nhật đến muộn. Nếu chưa nhận được xác nhận từ thiết bị ngoại tuyến, thể hiện “chờ xác nhận dừng”, không thể hiện “chưa lấy” như một kết luận chắc chắn.

### Bước 3. Chốt lượng theo hiện trạng thực tế

Tách lượng chưa lấy, đã lấy chưa đóng kiện, đã đóng kiện, đã bàn giao. Một lượt kiểm đếm hoặc quét có kiểm soát có thể cần thiết nếu tiến độ hệ thống chưa đáng tin cậy. Hủy phần chưa lấy chủ yếu là dừng công việc và giải phóng giữ chỗ. Hủy phần đã lấy phát sinh nghĩa vụ thu hồi với định danh hàng và nơi đang giữ.

Tại thời điểm chốt, ghi ai xác nhận, bằng chứng nào và mốc sự kiện nào đã được tính. Chênh lệch không được xóa bằng cách sửa số đã lấy cho khớp yêu cầu hủy.

### Bước 4. Phát hành phiếu thu hồi và bàn giao

Phiếu thu hồi phải liên kết với yêu cầu hủy, đơn, nhiệm vụ lấy và lượng đã lấy cần xử lý. Có thể có nhiều lần trả cho một phiếu, nhưng tổng xử lý không được vượt phạm vi còn mở nếu chưa có phê duyệt bổ sung.

Tại nguồn, xác định đơn vị chứa và kiểm tra hàng còn thuộc phạm vi phiếu. Khi giao cho người vận chuyển nội bộ, ghi lượng giao và người nhận trách nhiệm. Nếu dùng khay niêm phong, bằng chứng niêm phong và kiểm đếm phải phù hợp với chính sách kho; quét mã khay chỉ chứng minh nhận diện khay, không tự chứng minh mọi vật phẩm bên trong nếu chưa có quan hệ thành phần đáng tin cậy.

### Bước 5. Nhận, kiểm tra và phân loại

Người nhận xác nhận lượng thực nhận, SKU/lô/serial, đơn vị tính và tình trạng. Những kết quả có thể cùng xuất hiện trong một lần nhận:

- Đúng hàng, nguyên vẹn, đủ điều kiện cấp lại.
- Đúng hàng nhưng rách bao bì, ẩm, mất nhãn hoặc cần kiểm tra thêm.
- Sai hàng hoặc sai lô/serial.
- Thiếu so với lượng giao hoặc có lượng dư chưa rõ nguồn.

Vị trí nhận có thể chỉ là khu chờ kiểm tra, chưa phải vị trí khả dụng. Cần định nghĩa rõ hệ thống mở khả dụng lúc nhận đạt kiểm tra hay sau xác nhận cất vào vị trí. Nếu quy trình kho yêu cầu xác nhận cất hàng, hàng tốt đang nằm ở khu chờ vẫn không được cấp như hàng đã sẵn sàng lấy.

### Bước 6. Ghi nhận điều chuyển và mở khả dụng có điều kiện

Ghi luân chuyển từ khu chờ xuất/khay lấy sang vị trí nhận trả tương ứng. Sau đó mới áp dụng điều kiện chất lượng, vị trí, chủ sở hữu và giữ chỗ. Kết quả phải có thể truy ngược từ lượng khả dụng tăng đến giao dịch nhận trả, phiếu thu hồi và yêu cầu hủy.

Không dùng một giao dịch “cộng kho” rời rạc nếu hàng vẫn nằm trong tổng tồn của kho trước đó. Phải phân biệt điều chuyển nội bộ với bút toán xuất đã ghi và giao dịch đảo được cho phép. Quy tắc phụ thuộc cách hệ thống ghi nhận xuất kho, nhưng luôn cần một chuỗi đối ứng không làm phát sinh hàng từ hư không.

### Bước 7. Đối soát và đóng đúng phần

Đối chiếu lượng phải thu, lượng đã nhận, lượng đủ điều kiện cấp, lượng cách ly và lượng còn lệch. Đóng các phần đã đủ bằng chứng; phần thiếu tiếp tục có người chịu trách nhiệm và hạn xử lý theo chính sách. Nếu được phép đóng phiếu có chênh lệch, phải chỉ ra mã quyết định xử lý chênh lệch, không sửa lịch sử để phiếu trông như nhận đủ.

## Quy tắc định lượng để không trả tồn hai lần

### Đọc đúng ý nghĩa “tồn”

Một cách tách lượng dùng trong ví dụ của bài:

```text
Tổng hàng thực có trong kho
  = lượng khả dụng
  + lượng đang giữ cho nhu cầu hợp lệ
  + lượng chờ trả/chờ kiểm tra bị khóa cấp
  + lượng cách ly hoặc không đủ điều kiện khác
```

Đẳng thức chỉ dùng khi các nhóm được thiết kế loại trừ nhau, cùng thời điểm, cùng phạm vi chủ sở hữu/kho/SKU/đơn vị tính. Nếu hệ thống biểu diễn “đã lấy” vừa là một thuộc tính vị trí vừa thuộc lượng giữ cho đơn, không được cộng thêm nó lần nữa. Tương tự, không lấy tổng giữ chỗ của nhiều lớp kế hoạch để trừ nhiều lần cùng một vật phẩm.

“Tồn khả dụng” trong bài là lượng kho có thể cấp theo quy tắc vận hành hiện tại. Nó không nhất thiết đồng nghĩa lượng hứa giao trên hệ thống bán hàng, vì lượng hứa giao có thể tính thêm hàng đang về hoặc trừ tồn an toàn. Phải thống nhất tên chỉ tiêu trước khi nghiệm thu.

### Những bất biến cần bảo vệ

| Bất biến | Kiểm tra nghiệp vụ |
|---|---|
| Không tạo thêm hàng bằng hủy | Điều chuyển nội bộ không làm tăng tổng hàng thực có trong kho. |
| Không hủy vượt nhu cầu được phép | Tổng hủy được chấp nhận không vượt phần nhu cầu còn được phép hủy sau các quyết định trước đó. |
| Không trả vượt phạm vi thu hồi | Lượng nhận được gắn với phiếu không vượt lượng cần thu còn mở, trừ nhánh nhận dư có kiểm soát. |
| Không mở khả dụng hai lần | Một lượng đã mở khả dụng từ cùng giao dịch trả không được mở lại do gửi lại hoặc đồng bộ lại sự kiện. |
| Không tái cấp hàng chưa kiểm soát | Lượng đang chờ tìm, đang trên đường nội bộ, chờ kiểm tra hoặc cách ly không được coi là khả dụng. |
| Không làm mất nhu cầu còn lại | Phần đơn tiếp tục thực hiện và giữ chỗ của các đơn khác phải được giữ đúng. |
| Không xuất và thu hồi cùng một lượng | Hai tác vụ cạnh tranh phải có cơ chế quyết định nhánh có hiệu lực và xử lý nhánh đến muộn. |

Quy tắc “lượng nhận không vượt lượng còn mở” cần áp dụng vào kết quả ghi sổ có hiệu lực. Hai nhân viên cùng quét nhận 6 trên một phiếu còn 10 không được tạo tổng 12 chỉ vì mỗi màn hình trước khi gửi đều thấy còn 10. Hệ thống phải quyết định trên lượng đã được ghi nhận, không chỉ dựa vào kiểm tra giao diện.

### Không đồng nhất giải phóng giữ chỗ với mở khả dụng

Khi hủy được chấp nhận, nhu cầu của phần hủy có thể không còn hợp lệ. Tuy vậy, lượng đã lấy vẫn cần bị khóa bằng lý do chờ thu hồi cho đến khi được xử lý. Một mô hình có thể chuyển từ “giữ cho đơn” sang “chờ trả” thay vì giữ nguyên giữ chỗ thương mại. Mô hình khác giữ phân bổ kho đến khi xác nhận trả. Cả hai đều cần ngăn cấp trùng và hiển thị rõ nguyên nhân.

Điểm nghiệm thu là **hiệu lực nghiệp vụ cuối cùng và khả năng truy vết**, không phải bắt mọi hệ thống có cùng một tên bảng. Nếu một bước giải phóng làm tồn khả dụng tăng trước khi hàng sẵn sàng, quy tắc đang thiếu một khóa bảo vệ.

## Sản phẩm mẫu: hủy 10 trong 24 quyển đã lấy

### Dữ kiện và giả định

Kho K1 quản lý sổ tay SKU ST-A, lô L1, đơn vị tính quyển; toàn bộ thuộc cùng một chủ hàng. Đây là ví dụ giả lập, không phải chính sách mặc định của mọi kho.

- Kho có 80 quyển tốt. Đơn O-241 được giữ 24 quyển; các đơn khác đang giữ 10 quyển.
- Nhân viên đã lấy đủ 24 quyển cho O-241 và đặt tại khu chờ đóng gói. Chưa có xác nhận xuất ra ngoài kho, chưa bàn giao vận chuyển, chưa thu tiền COD.
- Khách yêu cầu hủy 10 quyển và tiếp tục nhận 14 quyển. Phạm vi này được chấp nhận, nhiệm vụ liên quan đã dừng để kiểm đếm.
- Sau tách hàng: khay T-GIU có 14 quyển tiếp tục thực hiện; khay T-TRA có 10 quyển phải thu hồi.
- Khi nhận trả: 8 quyển tốt được xác nhận cất vào vị trí khả dụng; 2 quyển bị ẩm được nhận vào khu cách ly. Không có thiếu hoặc dư.
- Kho mở khả dụng sau khi xác nhận vị trí cất và kết quả đạt kiểm tra. Không tính tồn an toàn, hàng đang về hoặc hàng của chủ khác trong ví dụ.

### Trước yêu cầu hủy

| Nơi/nhóm kiểm soát | Lượng | Ý nghĩa |
|---|---:|---|
| Vị trí lưu trữ: khả dụng | 46 | Có thể cấp cho nhu cầu mới |
| Vị trí lưu trữ: giữ cho đơn khác | 10 | Không thuộc phạm vi hủy |
| Khu chờ đóng gói: giữ cho O-241 | 24 | Đã lấy nhưng vẫn nằm trong tổng tồn kho |
| **Tổng hàng trong kho** | **80** | 46 + 10 + 24 |

Việc đã lấy 24 quyển không làm tổng tồn nội bộ giảm từ 80 xuống 56 theo giả định này; nó chuyển vị trí và trách nhiệm. Còn 56 quyển ở vị trí lưu trữ không có nghĩa khả dụng là 56, vì 10 quyển vẫn dành cho đơn khác.

### Sau chấp nhận hủy, trước nhận trả

| Nhóm kiểm soát | Lượng |
|---|---:|
| Khả dụng | 46 |
| Giữ cho các đơn khác | 10 |
| Giữ cho phần tiếp tục của O-241 | 14 |
| Chờ thu hồi từ T-TRA, chưa được cấp lại | 10 |
| **Tổng** | **80** |

Nhu cầu O-241 giảm từ 24 xuống 14, nhưng khả dụng vẫn là 46. Mười quyển không còn dành cho giao khách vẫn chưa trở lại trạng thái có thể cấp. Nếu hệ thống vừa giảm giữ chỗ 10 vừa không tạo kiểm soát chờ trả, nó có thể báo khả dụng 56 trong khi toàn bộ 10 quyển còn nằm ở khay chờ xuất.

### Sau nhận và phân loại

| Nơi/nhóm kiểm soát | Lượng | Nguồn bằng chứng |
|---|---:|---|
| Vị trí lưu trữ: khả dụng | 54 | 46 ban đầu + 8 nhận tốt đã xác nhận cất |
| Vị trí lưu trữ: giữ cho các đơn khác | 10 | Giữ nguyên phân bổ hợp lệ |
| Khu chờ đóng gói: giữ cho O-241 | 14 | Khay T-GIU và phần đơn tiếp tục |
| Khu cách ly: hàng ẩm | 2 | Kết quả nhận kiểm tra, không cấp xuất |
| **Tổng hàng trong kho** | **80** | 54 + 10 + 14 + 2 |

Kết luận đúng là: hủy được chấp nhận 10; thu hồi đã nhận đủ 10; khả dụng tăng 8; cách ly tăng 2; O-241 vẫn còn 14 phải thực hiện. Không kết luận “trả tồn khả dụng 10” chỉ vì phiếu thu hồi nhận đủ.

Về vị trí vật lý, khu lưu trữ có 64 quyển gồm 54 khả dụng và 10 giữ cho đơn khác; khu chờ đóng gói có 14; cách ly có 2. Hai cách tổng hợp theo vị trí và theo nhóm kiểm soát phải đối chiếu được, không cộng chúng vào nhau như các nguồn hàng độc lập.

### Những cách tính sai cần phát hiện

- **Cộng 10 vào khả dụng ngay lúc chấp nhận hủy:** báo 56 thay vì 46 trong thời gian chờ trả; nguy cơ cấp hàng chưa thu hồi.
- **Cộng tiếp 8 lúc nhận tốt sau khi đã cộng 10:** báo 64 thay vì 54; cùng phần hàng bị giải phóng rồi cộng lại.
- **Trừ 2 hàng ẩm khỏi tổng tồn mà không có giao dịch xử lý:** báo tổng 78 dù 2 quyển vẫn ở khu cách ly. Không khả dụng khác với không còn trong kho.
- **Giải phóng cả 24:** làm mất bảo vệ cho 14 quyển đơn vẫn cần giao.
- **Dùng 8 quyển của lô khác để khớp phiếu:** che mất trách nhiệm về hàng L1 và có thể vi phạm điều kiện cấp hàng.

Nếu sau đó có quyết định xử lý 2 quyển ẩm, đó là một sự kiện riêng có chứng từ và thẩm quyền tương ứng. Không giả định chúng tự trở thành khả dụng hoặc tự biến mất khi phiếu thu hồi được đóng.

### Sản phẩm bàn giao và lý do thiết kế

Bộ kết quả của O-241 bàn giao cho kho và bộ phận tiếp nhận gồm bản quyết định hủy, phiếu RT-241, kết quả tồn và điều kiện mở lại phần xuất tiếp:

| Thành phần đầu ra | Giá trị/điều kiện hoàn chỉnh của ca mẫu |
|---|---|
| Quyết định hủy | Chấp nhận hủy 10 quyển ST-A/L1; còn thực hiện 14; không ghi nhận hoàn tiền hay COD vì chưa phát sinh thu |
| Phiếu RT-241 | Phải thu 10; nhận thực tế 10; tốt đã cất 8; cách ly do ẩm 2; còn thiếu 0; liên kết O-241 và T-TRA |
| Kết quả tồn | Tổng 80; khả dụng 54; giữ đơn khác 10; giữ phần O-241 tiếp tục 14; cách ly 2 |
| Kiểm soát xuất tiếp | Chỉ 14 quyển trong T-GIU được phép tiếp tục; thành phần kiện và nhãn còn hiệu lực phải khớp 14 trước bàn giao |
| Kết thúc thu hồi | Đủ bằng chứng nhận 10 và phân loại 8/2 nên đóng nghĩa vụ nhận; trạng thái cách ly của 2 vẫn tiếp tục, không bị đóng theo phiếu |

Ba quyết định thiết kế cần giải thích khi duyệt sản phẩm này:

1. **Tách quyết định hủy và mở khả dụng:** nhu cầu giảm 10 ngay khi được chấp nhận nhưng khả dụng chỉ tăng 8 sau cất, vì hành động thương mại không thay cho kiểm soát vật lý.
2. **Giữ lượng cách ly trong tổng kho:** 2 quyển ẩm vẫn hiện hữu và có người giữ, nên phải truy vết được dù không được cấp. Thiết kế này tránh che thất thoát bằng cách xóa lượng không đạt chất lượng.
3. **Bảo vệ phần tiếp tục ở mức lượng và đơn vị chứa:** 14 quyển còn giao và 10 quyển đơn khác không thuộc quyết định hủy. Gắn T-GIU/T-TRA với phạm vi cụ thể giúp chặn nhãn cũ xuất lại phần đã hủy.

**Nhánh biên của cùng ca:** nếu RT-241 chỉ nhận 9, gồm 8 tốt đã cất và 1 ẩm, kết quả phải là 54 khả dụng + 10 giữ đơn khác + 14 giữ O-241 + 1 cách ly + 1 chờ xác minh = 80 theo sổ kiểm soát. Một quyển chờ xác minh không được khẳng định đang hiện hữu ở vị trí nào trước kiểm đếm. Phiếu còn thiếu 1 và chưa đóng nghĩa vụ nhận; người điều phối giữ liên kết lần bàn giao cuối và giao người xử lý. Không tăng khả dụng lên 55 hay sửa lượng phải thu xuống 9 để đóng đẹp báo cáo.

## Nhật ký sự kiện và bằng chứng cho từng lần bàn giao

Mỗi bước có hiệu lực tồn nên gắn với một định danh giao dịch duy nhất. Mã yêu cầu hủy, phiếu thu hồi và lần quét không phải lúc nào cũng là cùng một mã; cần liên kết để phân biệt “gửi lại” với “trả thêm một phần”.

### Dữ liệu tối thiểu

| Nhóm thông tin | Trường/ngữ nghĩa cần có |
|---|---|
| Liên kết nghiệp vụ | Mã yêu cầu hủy, đơn/dòng, nhiệm vụ lấy, phiếu thu hồi, giao dịch gốc nếu điều chỉnh |
| Định danh hàng | Chủ sở hữu, kho, SKU, đơn vị tính, lô/serial khi có, khay/kiện nguồn |
| Lượng | Lượng yêu cầu, lượng được phép, lượng giao, lượng nhận, lượng tốt, cách ly và chênh lệch |
| Bàn giao | Vị trí nguồn/đích, người giao, người nhận, bên đang chịu trách nhiệm |
| Thời gian | Lúc thao tác thực tế, lúc hệ thống nhận, lúc ghi nhận có hiệu lực; có chỉ báo ngoại tuyến |
| Quyết định | Loại sự kiện, lý do, quyền phê duyệt, trạng thái trước/sau hoặc phiên bản được kiểm tra |
| Chống lặp và chứng cứ | Mã sự kiện, mã thiết bị khi cần, kết quả xử lý, liên kết ảnh/biên bản theo chính sách |

Chỉ thu thập thông tin cần thiết, phân quyền xem ảnh hoặc thông tin khách hàng và áp dụng thời hạn lưu theo chính sách. Đối với thu hồi nội bộ, không cần sao chép dữ liệu cá nhân của người nhận hàng vào mọi dòng nhật ký kho.

### Ví dụ chuỗi sự kiện của phiếu RT-241

| Thứ tự ghi nhận có hiệu lực | Sự kiện | Lượng và kết quả | Tác động khả dụng |
|---:|---|---|---:|
| 1 | Chấp nhận hủy một phần O-241 | 10 quyển; còn thực hiện 14 | 0 |
| 2 | Xác nhận dừng và tách khay | T-TRA 10; T-GIU 14 | 0 |
| 3 | Giao trả từ khu chờ đóng gói | RT-241 giao 10 | 0 |
| 4 | Nhận và kiểm tra | Nhận 10: tốt 8, ẩm 2 | 0 nếu còn chờ xác nhận cất |
| 5 | Xác nhận cất lượng tốt | 8 vào vị trí hợp lệ | +8 |
| 6 | Ghi nhận 2 vào cách ly | Không đủ điều kiện cấp | 0 |
| 7 | Đối soát thu hồi | 10 phải thu = 8 tốt + 2 cách ly | 0 |

Đây là thứ tự minh họa của một quy trình có bước cất riêng. Hệ thống khác có thể gộp nhận đạt kiểm tra và cất nếu đó là một thao tác thực tế được kho công nhận. Không được tạo hai lần tăng khả dụng chỉ vì nhận và cất là hai sự kiện trong nhật ký.

### Bằng chứng không thể thay thế tùy tiện

Quét mã ở nguồn cho thấy có thao tác liên quan đến hàng tại nguồn, nhưng chưa chứng minh đích đã nhận. Quét mã vị trí đích cho thấy nhận diện vị trí, nhưng chưa tự chứng minh tình trạng chất lượng. Ảnh kiện có thể hỗ trợ tranh chấp, nhưng không thay thế danh sách serial khi nghiệp vụ bắt buộc quản lý từng serial.

Nếu hàng đã ra ngoài kho, nhật ký bàn giao với vận chuyển, bằng chứng giao hàng và bảng kê COD phải được xét trong nhánh tương ứng. Một bằng chứng giao thành công hợp lệ không bị xóa vì yêu cầu hủy đến muộn. Nếu có tranh chấp bằng chứng, giữ cả bằng chứng cũ, yêu cầu xác minh và kết quả điều chỉnh được phê duyệt.

## Xử lý các ngoại lệ thường gây trả tồn sai

### Quét trùng hoặc gửi lại do không nhận được phản hồi

Thiết bị gửi sự kiện nhận 8 quyển, máy chủ ghi nhận thành công nhưng phản hồi bị mất. Nhân viên bấm gửi lại. Nếu cùng mã sự kiện và cùng nội dung, hệ thống phải trả kết quả đã xử lý, không tạo thêm 8 quyển.

Nếu cùng mã sự kiện nhưng số lượng hoặc lô khác, không coi đó là cập nhật im lặng. Phải từ chối hoặc đưa vào xử lý xung đột. Nếu nhân viên thực sự trả thêm 2 quyển trong lần sau, dùng sự kiện mới, nhưng vẫn kiểm tra lượng phiếu còn mở và hàng thực nhận. Chống lặp theo mã quét không thay cho kiểm soát tổng lượng.

### Cập nhật đến sai thứ tự

Thiết bị báo “đã lấy thêm 3” sau khi hệ thống đã nhận yêu cầu dừng. Cần phân biệt thao tác thực hiện trước khi người lấy nhận lệnh dừng hay sau khi đã xác nhận dừng. Chỉ sắp xếp theo thời điểm máy chủ nhận có thể làm sai thực tế, nhưng cũng không được tin tuyệt đối đồng hồ thiết bị để tự đảo mọi quyết định.

Hệ thống lưu cả thời điểm xảy ra và tiếp nhận, kiểm tra quan hệ nhiệm vụ/phiên bản và đưa xung đột về đúng người xử lý. Nếu thêm 3 thực sự đã rời vị trí trước khi dừng, phải cập nhật nghĩa vụ thu hồi và giữ khóa lượng đó; không ghi nhận chúng là đã trả chỉ để giữ cân số.

### Thiết bị mất kết nối

Một quét thành công cục bộ không bảo đảm hệ thống trung tâm đã mở tồn. Màn hình cần phân biệt “đã lưu trên thiết bị”, “đang chờ đồng bộ”, “đã được chấp nhận” và “bị từ chối/xung đột”. Quy trình kho cần một nơi đặt hàng và người chịu trách nhiệm trong thời gian chờ, tránh để hàng trôi về làn xuất hoặc được lấy lại theo chỉ dẫn cũ.

Khi có hai thiết bị cùng nhận cho một phiếu, số còn mở trên thiết bị có thể lỗi thời. Khi kết nối lại, chỉ những giao dịch được chấp nhận mới có hiệu lực; phần xung đột cần kiểm đếm và điều chỉnh theo chứng cứ. Không yêu cầu nhân viên xóa thao tác thật mà không để lại dấu vết.

### Thiếu hàng, sai hàng hoặc dư hàng

Phiếu yêu cầu thu 10 nhưng nhận 9 thì ghi nhận thực tế 9. Không tự điền 10 để đóng phiếu. Phần thiếu có vị trí nghi vấn, bên bàn giao cuối cùng và người xử lý. Nếu 9 quyển gồm 8 đúng lô và 1 sai lô, không ghi cả 9 là hoàn trả đúng phạm vi; tách hàng chưa xác định để xác minh.

Nhận dư cũng là ngoại lệ. Hàng dư có thể thuộc đơn khác đang tiếp tục xuất. Không tự mở khả dụng cho lượng dư chỉ vì tổng kho đang có chênh lệch thiếu ở nơi khác. Ghi nhận hiện vật tại khu kiểm soát phù hợp và xác định nguồn trước khi điều chỉnh phân bổ.

### Hàng hỏng hoặc cần kiểm tra đặc biệt

Hàng bị ẩm, rơi vỡ, mất niêm phong hoặc không chứng minh được điều kiện bảo quản không được mở khả dụng theo mặc định. Quyền kết luận chất lượng có thể khác quyền nhận số lượng. Mã lý do cách ly và người quyết định giúp phân biệt hư hỏng trước lấy, trong khi lấy hay trong lúc thu hồi, nhưng không được suy trách nhiệm chỉ từ người quét cuối.

### Đơn mới vừa được cấp hàng trong lúc thu hồi

Chỉ cấp cho đơn mới từ lượng đã thực sự khả dụng. Nếu hệ thống đã cấp sai do giải phóng sớm, cần phát hiện xung đột, bảo vệ cả hai nhu cầu khỏi xuất trùng và xử lý lại phân bổ theo thẩm quyền. Không sửa lùi thời gian nhận trả để hợp thức hóa lần cấp sai.

### Đã bàn giao hoặc đã phát sinh COD

Nếu bảng kê bàn giao và xác nhận bên vận chuyển cho thấy kiện đã rời kho, nhánh “hoàn tác lấy” phải bị chặn hoặc chuyển quy trình. Hủy vận đơn chỉ thay đổi chỉ dẫn vận chuyển theo kết quả được xác nhận; không phải phiếu nhập hàng.

Đối với COD, tiền dự kiến thu, tiền đã thu tại một lần giao, tiền người giao giữ và tiền đã nộp bảng kê là các trạng thái khác nhau. Hủy phần hàng chưa giao có thể cần thay đổi số phải thu theo chính sách, nhưng không được xóa số tiền đã thu có bằng chứng. Nếu đã giao một phần và phát sinh lệch COD, lập đối soát gắn đơn, vận đơn, lần giao, bằng chứng giao và bảng kê; thu hồi tồn và xử lý tiền là hai chuỗi liên kết nhưng không tự thay thế nhau.

## Quy tắc nghiệp vụ có thể đưa vào đặc tả

Các mã dưới đây dùng để tham chiếu trong bài; dự án thực tế cần chốt chính sách với kho và các bên liên quan.

| Mã | Quy tắc | Dấu hiệu kiểm tra được |
|---|---|---|
| BR-01 | Chỉ tiếp nhận lượng hủy trong phạm vi được phép; quyết định một phần phải nêu lượng còn thực hiện | Tổng lượng đơn được phân rã rõ, không âm và không mất phần còn lại |
| BR-02 | Không coi yêu cầu dừng là xác nhận chưa lấy; cập nhật muộn phải được đối soát | Có trạng thái chờ và nhánh xử lý xung đột |
| BR-03 | Hàng đã lấy chỉ mở khả dụng khi thỏa điều kiện nhận, chất lượng, vị trí và phân bổ | Truy từ lượng tăng về đủ chứng cứ của các điều kiện |
| BR-04 | Mỗi giao dịch nhận trả có hiệu lực một lần; gửi lại không làm tăng lượng | Nhật ký lặp liên kết cùng kết quả đã xử lý |
| BR-05 | Tổng nhận được chấp nhận không vượt phần còn mở nếu chưa xử lý ngoại lệ | Hai yêu cầu đồng thời không tạo lượng vượt |
| BR-06 | Không dùng quyền sửa đơn để tự kết luận hàng đạt chất lượng hoặc xóa chênh lệch | Phân quyền và lịch sử phê duyệt riêng |
| BR-07 | Nhận hàng đúng số lượng nhưng chưa đạt chất lượng không làm tăng khả dụng | Lượng cách ly vẫn trong tổng tồn nhưng ngoài tập có thể cấp |
| BR-08 | Chứng từ/nhãn cũ không được tiếp tục dùng cho phần hàng đã hủy | Quét xuất kiểm tra phạm vi còn hiệu lực |
| BR-09 | Nếu đã bàn giao ra ngoài kho, không ghi trả tồn bằng luồng thu hồi nội bộ chưa nhận hàng | Có nhánh chuyển quy trình và trạng thái chờ nhận thực tế |
| BR-10 | Điều chỉnh sai sót phải tham chiếu giao dịch gốc và giữ lịch sử | Không xóa hoặc ghi đè nhật ký có hiệu lực để che sai |

### Phân quyền và trách nhiệm

- Bộ phận tiếp nhận có thể tạo yêu cầu, nhưng quyền chấp nhận hủy phụ thuộc chính sách theo công đoạn.
- Người điều phối kho xác nhận dừng và giao trách nhiệm thu hồi; không mặc nhiên có quyền kết luận mọi hàng là tốt.
- Người giao và người nhận xác nhận lượng trong phạm vi bàn giao của mình.
- Người kiểm tra chất lượng hoặc người được ủy quyền quyết định khả năng cấp lại theo tiêu chuẩn mặt hàng.
- Người xử lý chênh lệch có quyền phê duyệt điều chỉnh theo hạn mức; quyết định phải có lý do và căn cứ.

Kho nhỏ có thể một người đảm nhiệm nhiều vai trò. Khi đó vẫn cần biết người đó thực hiện quyết định nào và quyền nào, thay vì bỏ dấu vết vì “cùng một người”. Các giao dịch rủi ro cao có thể cần bước kiểm soát độc lập theo chính sách.

## Tiêu chí nghiệm thu theo kết quả quan sát được

### AC-01. Hủy một phần sau lấy, nhận tốt và cách ly

**Cho trước** dữ kiện của O-241: tổng 80, khả dụng 46, giữ cho đơn khác 10, đã lấy 24. **Khi** chấp nhận hủy 10, nhận lại 8 tốt đã cất và 2 cách ly. **Thì** đơn còn nhu cầu 14; khả dụng là 54; giữ cho đơn khác vẫn 10; cách ly là 2; tổng kho vẫn 80; phiếu thu hồi thể hiện nhận đủ 10 nhưng không ghi cả 10 là khả dụng.

### AC-02. Gửi lại sự kiện đã thành công

**Cho trước** giao dịch xác nhận cất 8 quyển đã được chấp nhận. **Khi** thiết bị gửi lại cùng mã sự kiện và nội dung sau khi mất phản hồi. **Thì** trả kết quả của lần đã xử lý; khả dụng không đổi thêm; không tạo giao dịch điều chuyển thứ hai; người vận hành biết yêu cầu đã thành công trước đó.

### AC-03. Hai lần nhận vượt phần còn mở

**Cho trước** phiếu còn 10 quyển phải thu, hai nhân viên đồng thời gửi nhận 6 quyển mỗi người bằng hai mã sự kiện khác nhau. **Khi** xử lý hai yêu cầu. **Thì** tổng lượng được chấp nhận theo phiếu không vượt 10; phần vượt không được tự cộng khả dụng; giao diện chỉ rõ lượng đã chấp nhận và phần cần đối soát. Cách chấp nhận một phần hay từ chối toàn yêu cầu sau phải được đặc tả rõ, không để mỗi thiết bị tự suy đoán.

### AC-04. Nhận sai serial hoặc sai lô

**Cho trước** phiếu thu hồi yêu cầu lô L1 hoặc một tập serial cụ thể. **Khi** quét hàng ngoài phạm vi đó. **Thì** không hoàn thành nghĩa vụ thu hồi của hàng đúng; không giải phóng giữ chỗ theo dữ liệu sai; chuyển ngoại lệ có nhận diện hàng thực tế và người xử lý.

### AC-05. Cập nhật lấy hàng đến muộn

**Cho trước** yêu cầu dừng đã được gửi nhưng chưa xác nhận trên thiết bị ngoại tuyến. **Khi** một sự kiện lấy hàng thực tế trước khi nhận lệnh dừng được đồng bộ. **Thì** hệ thống không bỏ qua sự kiện và cũng không tự mở tồn; giữ dấu vết thời gian, tính lại phạm vi cần đối soát và chỉ cho đóng sau khi xung đột được xử lý theo quyền.

### AC-06. Nhận thiếu

**Cho trước** phiếu phải thu 10. **Khi** người nhận xác nhận thực nhận 9 tốt. **Thì** chỉ 9 được xử lý nhận; lượng khả dụng chỉ tăng sau khi 9 thỏa đủ điều kiện; còn 1 chờ xử lý; không tự đổi lượng phải thu về 9 để đóng phiếu.

### AC-07. Đã bàn giao cho vận chuyển

**Cho trước** phần hàng có xác nhận bàn giao hợp lệ. **Khi** người dùng yêu cầu hủy. **Thì** không cho dùng xác nhận thu hồi nội bộ chưa có hàng để tăng tồn; hiển thị nhánh xử lý phù hợp và giữ liên kết với vận đơn/bảng kê bàn giao. Nếu đã có kết quả giao và COD, các bằng chứng đó còn nguyên để đối soát.

### AC-08. Bảo toàn phần đơn tiếp tục thực hiện

**Cho trước** đơn hủy 10 và giữ 14, có kiện/nhãn cũ chứa cả 24. **Khi** hoàn tất tách hàng. **Thì** phần xuất tiếp chỉ chứa 14 đúng hàng; nhãn và chứng từ còn hiệu lực khớp thành phần mới theo quy trình; quét kiện cũ không được đưa 10 đã hủy trở lại làn xuất.

### AC-09. Quyền không đủ

**Cho trước** người nhận hàng không có quyền bỏ cách ly. **Khi** họ cố chuyển hàng ẩm sang khả dụng. **Thì** thao tác bị ngăn hoặc chuyển xin duyệt theo chính sách; lượng không thay đổi trước quyết định hợp lệ; có dấu vết yêu cầu và kết quả.

## Câu hỏi khảo sát và chỉ số theo dõi có ích

### Hỏi kho điều gì trước khi chốt quy tắc?

1. Ở công đoạn nào kho còn có thể dừng xuất chắc chắn? Bằng chứng xác nhận dừng là gì?
2. Tiến độ trên thiết bị và tiến độ trung tâm có thể lệch nhau bao lâu? Trong thời gian đó hàng được đặt ở đâu?
3. Hàng đã lấy còn nằm trong tổng tồn kho hay đã ghi xuất? Giao dịch đảo nào được phép, ai duyệt?
4. Vị trí nào có thể cấp hàng mới? Khu nhận trả và khu chờ kiểm tra có bị chặn cấp không?
5. Các nhóm hàng nào bắt buộc kiểm tra lại bao bì, serial, hạn dùng hoặc điều kiện bảo quản?
6. Nếu một kiện chứa nhiều đơn, quy trình mở kiện và bảo vệ phần không hủy như thế nào?
7. Ai chịu trách nhiệm khi người giao ghi 10 nhưng người nhận chỉ xác nhận 9? Cần biên bản/bằng chứng nào?
8. Hệ thống nào là nguồn xác định phần hủy được chấp nhận, phần xuất còn hiệu lực và tiền COD phải đối soát?
9. Nhãn đã in, bảng kê gom chuyến và nhiệm vụ ngoại tuyến có được vô hiệu hoặc cập nhật nhất quán không?
10. Khi không thể thu hồi đủ, điều kiện đóng ngoại lệ là gì và ai có quyền quyết định?

Các câu trả lời cần được chuyển thành điều kiện kiểm tra cụ thể. “Kho sẽ tự xử lý” không đủ cho nhánh thiếu hàng nếu hệ thống vẫn tự đóng phiếu và báo tồn khả dụng tăng đủ.

### Chỉ số không nên đánh đồng

| Chỉ số | Cách đọc | Lưu ý |
|---|---|---|
| Lượng chờ thu hồi | Lượng phải thu đã xác nhận trừ lượng đã nhận/được xử lý hợp lệ | Không trừ chỉ vì có yêu cầu giao trả chưa được nhận |
| Thời gian chờ thu hồi | Từ mốc phiếu đủ điều kiện thực hiện đến mốc nhận tương ứng | Với nhận nhiều lần, theo dõi phần còn mở và tuổi của nó |
| Tỷ lệ nhận tốt | Lượng đạt kiểm tra trên lượng thực nhận, cùng đơn vị và phạm vi | Khác tỷ lệ thu hồi đủ so với lượng phải thu |
| Thời gian từ nhận tốt đến khả dụng | Khoảng chờ cất/gỡ khóa sau khi hàng đạt kiểm tra | Giúp thấy hàng tốt bị kẹt ở khu chờ, không chỉ hiệu suất lấy hàng |
| Ngoại lệ quét/giao dịch | Số trường hợp lặp, vượt lượng, sai định danh, xung đột cần xử lý | Một lần gửi lại an toàn không đồng nghĩa phát sinh thất thoát |
| Chênh lệch sau thu hồi | Thiếu, dư, sai hàng, sai lô/serial theo từng phiếu | Không bù trừ các phiếu độc lập để che mất trách nhiệm |

Khi báo cáo “đã hủy xong”, nên cho biết còn bao nhiêu lượng chờ thu hồi, cách ly hoặc đối soát. Một tỷ lệ đóng yêu cầu đẹp có thể che lượng hàng bị kẹt nếu chỉ đo kết quả thương mại.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Hệ quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| Chấp nhận hủy 10 rồi mở khả dụng ngay 10 | Đơn mới có thể được cấp hàng còn nằm tại khay chờ xuất | Tạo kiểm soát chờ thu hồi cho phần đã lấy; chỉ mở từng lượng sau nhận, kiểm tra và cất theo quy trình |
| Dùng giao dịch nhập tăng tổng tồn cho hàng chưa từng ra khỏi kho | Tồn sổ vượt hàng thực tế; điều chuyển vị trí bị ghi thành mua/nhập mới | Đối chiếu cách ghi xuất của hệ thống; trong ca O-241 dùng luân chuyển trạng thái/vị trí và giữ tổng 80 |
| Nhận đủ 10 thì kết luận cả 10 bán lại được | Hàng ẩm hoặc chưa kiểm tra lọt sang đơn mới | Ghi riêng thực nhận, tốt đã cất, cách ly và chờ kiểm tra; chỉ 8 tốt đủ điều kiện trong ca mẫu được tăng khả dụng |
| Dùng mã mới cho cùng lần gửi lại sau mất phản hồi | Một lần trả bị ghi hai lần và có thể vượt phiếu | Duy trì định danh sự kiện khi gửi lại cùng thao tác; đối chiếu kết quả cũ và kiểm soát thêm tổng lượng còn mở |
| Sửa số đã lấy về 0 để hủy cho nhanh | Mất dấu hàng tại khay và trách nhiệm của người đang giữ; cập nhật ngoại tuyến gây lệch tiếp | Xác nhận dừng, đối soát lượng đã lấy và phát hành phiếu thu hồi; lưu điều chỉnh có tham chiếu thay vì xóa lịch sử |
| Hủy cả kiện/giữ chỗ dù đơn chỉ hủy một phần | Phần còn giao mất phân bổ, hoặc hàng đơn khác bị trả nhầm | Kiểm tra thành phần kiện, tách đúng lượng và cập nhật nhãn; đối chiếu phần tiếp tục sau thao tác |
| Hủy vận đơn rồi cộng tồn, đồng thời xóa số COD đã thu | Hệ thống báo có hàng chưa quay về và mất căn cứ đối soát tiền | Dựa bảng kê bàn giao để chuyển nhánh thu hồi ngoài kho; chỉ nhận lại thực tế mới xét tồn, giữ bằng chứng giao và bảng kê COD để xử lý tiền riêng |

## Bài thực hành

Các bài tập dưới đây độc lập, không cộng dồn tồn hoặc sự kiện giữa các bài.

### Bài 1. Hủy toàn bộ nhưng chỉ một phần hàng đã lấy

Kho có 120 sản phẩm cùng SKU/lô và cùng chủ sở hữu. Đơn A giữ 30, các đơn khác giữ 20. Kho đã lấy 18 cho A; 12 vẫn ở vị trí lưu trữ. Khả dụng trước hủy là 70. Yêu cầu hủy toàn bộ A được chấp nhận. Nhiệm vụ được xác nhận dừng, không có cập nhật ngoại tuyến chưa đối soát. Mười tám sản phẩm được nhận trả: 16 tốt đã cất, 2 cách ly. Hàng vẫn ở trong tổng tồn kho suốt quá trình.

Yêu cầu: tính khả dụng sau xử lý; lập phân rã tổng 120; giải thích vì sao không cộng cả 30 rồi cộng thêm 16; nêu hai bằng chứng cần có để giải phóng 12 chưa lấy.

### Bài 2. Mất phản hồi và quét tiếp

Phiếu thu hồi cần 12 sản phẩm. Sự kiện R1 nhận 7 tốt đã được máy chủ chấp nhận, nhưng thiết bị không nhận phản hồi. Thiết bị gửi lại R1 cùng nội dung. Sau đó thiết bị khác gửi R2 nhận 6, cho biết đây là một lần nhận mới. Không có phê duyệt nhận dư và chưa kiểm đếm xác định nguồn hàng dư.

Yêu cầu: phân biệt cách xử lý R1 gửi lại với R2; xác định phần còn mở trước R2; mô tả kết quả không được phép; viết một tiêu chí nghiệm thu cho thông báo trả về thiết bị.

### Bài 3. Hủy đến muộn sau giao một phần

Đơn B có 6 sản phẩm. Nhật ký xác nhận 6 đã được bàn giao cho vận chuyển. Bằng chứng lần giao ghi nhận giao thành công 4, còn 2 đang theo quy trình giao lại. Có bảng ghi tiền COD đã thu cho phần giao thành công; số tiền trên bảng kê nộp về chưa khớp. Khách yêu cầu hủy phần còn lại.

Yêu cầu: chỉ ra vì sao không dùng “trả tồn sau lấy” để cộng ngay 2; nêu các đối tượng cần liên kết khi đối soát; mô tả điều kiện để 2 sản phẩm trở lại khả dụng; giải thích vì sao tồn và COD không thể cùng được giải quyết bằng nút hủy.

### Bài 4. Thiết kế xử lý cập nhật đến sai thứ tự

Kho có 35 sản phẩm cùng SKU/lô/chủ sở hữu: 22 khả dụng, 5 giữ cho đơn khác và 8 đã lấy cho đơn C. Hủy 3 của C được chấp nhận sau khi dừng chắc chắn; 5 tiếp tục xuất, chưa bàn giao vận chuyển. Phiếu RC cần thu 3. Chính sách mở khả dụng sau kiểm tra đạt và cất; lượng chờ kiểm tra không được cấp.

Các thông điệp về trung tâm theo thứ tự sau: S2 xác nhận cất 2 tốt, tham chiếu lần nhận R2 chưa có ở trung tâm; R2 nhận 3 gồm 2 tốt và 1 chờ kiểm tra; R2 được gửi lại cùng mã/nội dung; người nhận không có quyền chất lượng yêu cầu chuyển 1 chờ kiểm tra sang khả dụng. Không có bằng chứng nhận hoặc cất nào khác.

Yêu cầu: lập bảng quyết định cho bốn thông điệp, nêu trạng thái chờ/từ chối/chấp nhận và tác động khả dụng; tính phân rã cuối sau khi đã đối soát được quan hệ S2–R2 hợp lệ; viết hai tiêu chí Given–When–Then chứng minh không mở tồn sớm hoặc vượt quyền. Chọn rõ cách giữ sự kiện đến sớm, không giả định S2 tự thay thế được R2.

## Đáp án bài thực hành

<details>
<summary>Xem đáp án và giải thích cho 4 bài thực hành</summary>

### Bài 1

Giải phóng 12 chưa lấy sau khi dừng chắc chắn làm khả dụng từ 70 lên 82. Nhận 16 tốt đã cất làm khả dụng lên **98**. Hai sản phẩm cách ly không khả dụng. Phân rã cuối: 98 khả dụng + 20 giữ cho đơn khác + 2 cách ly = 120. Toàn bộ nhu cầu A đã chấm dứt; không còn 18 giữ cho A.

Không cộng 30 rồi cộng 16 vì trong 30 đã có cả 18 đang chờ trả. Nếu cộng ngay cả 30, hệ thống đã coi 18 đó là sẵn sàng, rồi nhận trả lại cộng lần nữa. Hai bằng chứng quan trọng cho 12 chưa lấy là xác nhận nhiệm vụ đã dừng/không còn tác vụ có thể lấy lượng đó và dữ liệu tiến độ đã được đối soát, gồm các cập nhật ngoại tuyến nếu có. Đồng thời phải kiểm tra 12 còn ở trạng thái/vị trí đủ điều kiện cấp và giải phóng đúng phân bổ của A.

### Bài 2

R1 gửi lại là cùng một giao dịch: trả kết quả cũ, không nhận thêm 7. Trước R2, đã nhận 7 và còn mở 5. R2 là một sự kiện mới nên không được bỏ qua chỉ vì đã có một lần nhận, nhưng cũng không được tự chấp nhận cả 6 để tổng thành 13.

Đặc tả phải chọn rõ từ chối R2 để kiểm đếm hoặc chỉ chấp nhận phần 5 với nhánh xử lý riêng cho 1 còn lại theo quy trình được phép. Trong mọi trường hợp, không tự đưa lượng chưa rõ nguồn vào khả dụng. Một tiêu chí thông báo: khi R1 gửi lại, thiết bị hiển thị đã xử lý trước đó, lượng đã chấp nhận 7, phần còn mở 5 và không tạo yêu cầu nhận lại 7 như một thao tác mới.

### Bài 3

Yêu cầu hủy không đưa hai sản phẩm đang ở bên vận chuyển trở lại quyền giữ hàng của kho. Cần chặn giao/thu hồi theo chính sách, nhận xác nhận từ bên vận chuyển và đợi hàng thực tế trở lại. Sau nhận phải kiểm tra đúng hàng, tình trạng, vị trí cất và các giữ chỗ/khóa liên quan trước khi mở khả dụng. Nếu chỉ có một sản phẩm quay về tốt thì chỉ lượng đó có thể đủ điều kiện; không tự mở cả hai theo yêu cầu.

Liên kết cần có: đơn và dòng/phần hủy, kiện, vận đơn, bảng kê bàn giao, từng lần giao, bằng chứng giao, phiếu thu hồi/nhận trả và bảng kê COD. Bốn sản phẩm đã giao thành công cùng tiền đã thu là lịch sử phải giữ để đối soát; lệch tiền nộp về phải được xác minh theo chứng từ tiền. Yêu cầu hủy hai còn lại không xóa kết quả giao bốn, không chứng minh tiền đã hoàn và không chứng minh hai đã quay về kho.

### Bài 4

Một phương án là giữ S2 ở trạng thái chờ đối soát phụ thuộc, không tự ghi có khả dụng:

| Thông điệp | Quyết định | Tác động khả dụng |
|---|---|---:|
| S2 đến trước R2 | Lưu chờ xác minh lần nhận, định danh hàng, lượng và vị trí; chưa coi đã trả tồn | 0 |
| R2 nhận 3: tốt 2, chờ kiểm tra 1 | Nhận đúng 3; sau đó xác minh S2 hợp lệ và áp dụng cất 2 đúng một lần | +2 sau xác minh S2 |
| R2 gửi lại cùng nội dung | Trả kết quả nhận cũ, không tạo thêm phiếu/giao dịch nhận hay áp dụng S2 lần nữa | 0 |
| Người không đủ quyền yêu cầu mở 1 | Từ chối hoặc chuyển xin duyệt; chưa có quyết định chất lượng hợp lệ nên giữ chờ kiểm tra | 0 |

Kết quả cuối: **24 khả dụng + 5 giữ đơn khác + 5 giữ phần C tiếp tục + 1 chờ kiểm tra = 35**. Phiếu nhận đủ 3 nhưng chỉ 2 đã đủ điều kiện cấp. Việc S2 đến sớm không làm bằng chứng nhận trở nên không cần thiết; cũng không được áp dụng lại S2 sau mỗi lần R2 gửi lại.

- **Cho trước** trung tâm chưa nhận R2, **khi** S2 tới, **thì** lưu S2 chờ đối soát và khả dụng vẫn 22; chỉ sau khi R2 hợp lệ và quan hệ lượng/vị trí được xác minh mới thành 24.
- **Cho trước** 1 sản phẩm chờ kiểm tra và người thao tác không có quyền quyết định chất lượng, **khi** họ yêu cầu mở khả dụng, **thì** không tăng tồn khả dụng và ghi kết quả từ chối/chờ duyệt có người xử lý.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hủy nhu cầu hợp lệ và hoàn tất trả tồn phải là hai kết quả riêng?
2. Nhận đủ hàng nhưng còn cách ly có mâu thuẫn với việc đóng nghĩa vụ nhận không? Điều kiện nào phải còn hiển thị?
3. Mã sự kiện chống lặp giải quyết được điều gì, và vì sao vẫn phải kiểm tra lượng còn mở của phiếu?
4. Bằng chứng quét ở nguồn và xác nhận cất ở đích khác nhau thế nào về giá trị kiểm soát?
5. Khi bảng kê xác nhận hàng đã bàn giao vận chuyển, điều gì thay đổi trong xử lý yêu cầu hủy sau lấy?
6. Vì sao phải giữ cả thời điểm thao tác thực tế và thời điểm trung tâm tiếp nhận thay vì chỉ lấy thời điểm đến sau cùng làm đúng?

<details>
<summary>Xem đáp án và giải thích cho 6 câu hỏi tự kiểm tra</summary>

1. Hủy nhu cầu xác định phần không còn phải giao; trả tồn xác định hàng nào đã trở lại nơi, tình trạng và phân bổ có thể cấp. Nếu gộp hai kết quả, hàng chưa thu hồi có thể được bán hoặc lấy lần nữa.
2. Không mâu thuẫn nếu toàn bộ lượng phải thu đã được nhận và phân loại có chứng cứ. Tuy vậy, lượng cách ly, vị trí, người chịu trách nhiệm và quy trình xử lý chất lượng vẫn phải còn; đóng phiếu không tự làm lượng đó tốt lại.
3. Mã sự kiện giúp cùng một thao tác gửi lại chỉ có hiệu lực một lần. Hai thao tác thực sự khác mã vẫn có thể cộng vượt phiếu, nên phải kiểm soát tổng nhận có hiệu lực với lượng còn mở, kể cả xử lý đồng thời.
4. Quét nguồn hỗ trợ định danh nơi giao và bên chuyển trách nhiệm; không chứng minh đích đã nhận hoặc chất lượng đạt. Xác nhận cất gắn hàng với vị trí có thể cấp nhưng cũng cần liên kết nhận và kết quả kiểm tra, không chỉ quét mã vị trí trống.
5. Hàng không còn được thu hồi bằng cách hoàn tác nội bộ trên màn hình. Cần nhánh chặn giao/thu hồi ngoài kho, xác nhận nhận lại thực tế và kiểm tra điều kiện cấp; bằng chứng giao và COD đã phát sinh vẫn được giữ để đối soát riêng.
6. Sự kiện có thể đến muộn vì ngoại tuyến; thời điểm tiếp nhận không chứng minh thứ tự thao tác vật lý. Giữ hai mốc cùng quan hệ nhiệm vụ/phiên bản cho phép đối soát xung đột, thay vì tự tin đồng hồ thiết bị hoặc ghi đè theo thông điệp mới nhất.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi hủy chỉ rõ đơn/dòng, lượng, đơn vị tính và lượng còn tiếp tục thực hiện.
- [ ] Có bằng chứng dừng công việc liên quan; cập nhật ngoại tuyến chưa rõ được giữ chờ đối soát, không coi mặc định là chưa lấy.
- [ ] Mỗi lượng đã lấy cần thu hồi có nguồn, đơn vị chứa và bên đang chịu trách nhiệm.
- [ ] Định danh chủ sở hữu, kho, SKU, lô/serial và đơn vị tính được giữ suốt chuỗi trả hàng.
- [ ] Nhận thực tế, tốt đã cất, chờ kiểm tra, cách ly và thiếu/dư được phân rã không chồng lặp.
- [ ] Tồn khả dụng chỉ tăng sau đủ điều kiện đã chốt, không tăng khi mới chấp nhận hủy hoặc phát hành phiếu thu hồi.
- [ ] Điều chuyển nội bộ không làm tăng tổng tồn; nhóm tồn cuối đối chiếu được với đầu kỳ và các giao dịch ngoài kho hợp lệ.
- [ ] Gửi lại cùng sự kiện không có hiệu lực lần hai; hai sự kiện khác nhau đồng thời không nhận vượt lượng còn mở.
- [ ] Phần tiếp tục xuất và giữ chỗ của đơn khác còn nguyên; kiện và nhãn cũ không xuất lại lượng đã hủy.
- [ ] Hàng đã bàn giao, bằng chứng giao và tiền COD được xử lý qua đúng nhánh; quyền hủy đơn không xóa bằng chứng hoặc tự bỏ cách ly.

## Ghi nhớ khi rà soát một yêu cầu hủy sau lấy hàng

Trước khi cho phép hiển thị “đã trả tồn khả dụng”, hãy lần theo chuỗi: **phạm vi hủy hợp lệ → chặn xuất có xác nhận → xác định lượng đã lấy và người giữ → bàn giao thu hồi → nhận thực tế → kết luận chất lượng → vị trí có thể cấp → gỡ đúng phân bổ/khóa → đối soát không trùng**.

Nếu thiếu một mắt xích, cần trạng thái chờ hoặc ngoại lệ có trách nhiệm rõ ràng, không thay bằng một lượng tồn đẹp trên màn hình. Một thiết kế tốt làm cho đơn hàng, hàng trong kho, chứng từ giao nhận và tiền COD có thể đối chiếu với nhau, trong khi vẫn giữ đúng ranh giới của từng loại bằng chứng.

## Tài liệu tham khảo

1. [Microsoft Learn — Cancel warehouse work for exception handling](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/cancel-warehouse-work). Tra cứu sự khác nhau giữa hủy tác vụ, hoàn thành cất vật lý và điều chuyển tồn; tài liệu nhấn mạnh không dùng điều chỉnh lượng để xóa số dư khi hàng vẫn tồn tại. Đây là ví dụ cơ chế của Dynamics 365, không phải quy trình mặc định của mọi kho.
2. [Microsoft Learn — Reservations cannot be removed when canceling an order](https://learn.microsoft.com/en-us/troubleshoot/dynamics-365/supply-chain/sales/cancel-order-reservations-not-removed). Đối chiếu quan hệ giữa công việc kho, đảo lượng đã lấy và giữ chỗ khi hủy đơn; dùng để khảo sát phụ thuộc vận hành, không sao chép thao tác phần mềm thành quy tắc chung.
3. [GS1 — What is Electronic Product Code Information Services (EPCIS)?](https://support.gs1.org/support/solutions/articles/43000755325-what-is-electronic-product-code-information-services-epcis-). Tra cứu cấu trúc thông tin sự kiện theo hàng gì, lúc nào, ở đâu và ngữ cảnh nghiệp vụ; hỗ trợ thiết kế nhật ký nhận/trả và truy vết bàn giao. EPCIS không tự quy định quyền hủy, tiêu chuẩn chất lượng hay công thức khả dụng của kho.
