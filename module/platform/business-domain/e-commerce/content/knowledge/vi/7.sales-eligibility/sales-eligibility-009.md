# Xác định thứ tự giải thích khi sản phẩm đồng thời vi phạm nhiều điều kiện

> **Trọng tâm:** Chọn lý do giải thích chính, lý do bổ sung và hành động hữu ích khi một dòng hàng đồng thời vướng nhiều điều kiện mua. **Nguyên tắc cốt lõi:** Quyết định quyền mua trước, lọc đúng quyền công bố rồi mới xếp thứ tự giải thích; sửa thông báo không được bỏ qua chặn bán, tạo cam kết tồn hoặc tự đổi tiền khách phải trả.

## Mục tiêu học tập

- Phân biệt điều kiện không đạt, thiếu dữ kiện, chưa xác định và chưa đánh giá trong một quyết định mua.
- Thiết kế danh mục mã lý do, phạm vi tác động và quy tắc phân xử đồng hạng ổn định.
- Xác định lý do chính, lý do bổ sung và hành động tiếp theo cho từng dòng giỏ theo đúng quyền công bố.
- Kiểm chứng giải thích khi đổi địa chỉ, tranh sản phẩm cuối hoặc gửi lại yêu cầu đã thành công.
- Tính lại tiền của giỏ thay đổi và bảo vệ quyền hoàn từng dòng sau mua, không lẫn với điều kiện mở bán hiện tại.

Một sản phẩm có thể vừa hết thời gian mở bán, vừa không phục vụ địa chỉ giao hàng của khách, vừa không còn đủ tồn khả dụng. Nếu mỗi lần người dùng thử mua lại thấy một thông báo khác, khách khó biết nên chờ, đổi địa chỉ hay chọn sản phẩm khác. Nếu hệ thống chỉ nói “hết hàng”, khách có thể chờ hàng về dù sản phẩm thực tế đã ngừng bán.

Phân tích nghiệp vụ cần xác định **lý do nào được giải thích trước, những lý do nào được giải thích kèm và hành động nào thực sự giúp khách tiếp tục**. Thứ tự này là chính sách giải thích một quyết định mở bán, không phải thứ tự tùy ý của các câu lệnh kiểm tra.

Bài học đặt trong nghiệp vụ thương mại điện tử: đánh giá theo sản phẩm hoặc biến thể, từng dòng giỏ hàng, địa chỉ và kênh mua; giữ nhất quán từ trang sản phẩm đến đặt hàng; đồng thời không làm lộ các hạn chế nội bộ hoặc biến thông báo giao diện thành cam kết giữ hàng.

## 1. Hiểu đúng “vi phạm nhiều điều kiện”

### 1.1. Một ví dụ xuyên suốt

Cửa hàng bán bộ quà S qua kênh trực tuyến. Chính sách giả định của cửa hàng quy định:

- Chỉ bán trong khoảng thời gian mở bán đã công bố.
- Chỉ giao đến các vùng được hỗ trợ cho bộ quà này.
- Số lượng mua tối đa là 2 bộ cho một tài khoản trong chiến dịch.
- Chỉ xác nhận số lượng có thể mua sau khi kiểm tra tồn khả dụng và tạo giữ chỗ thành công.

Khách thêm 3 bộ S vào giỏ. Khi xác nhận đơn, thời gian bán đã kết thúc, địa chỉ hiện tại ngoài vùng phục vụ và tồn khả dụng chỉ còn 1 bộ.

Có ít nhất bốn kết quả kiểm tra không đạt: thời gian, vùng phục vụ, hạn mức tài khoản và tồn đáp ứng số lượng. Nhưng thông báo “Chỉ còn 1 bộ, hãy giảm số lượng” không phải hướng dẫn tốt: giảm còn 1 bộ vẫn không thể mua vì đã hết thời gian mở bán.

Một cách giải thích phù hợp hơn là:

> Bộ quà S đã kết thúc đợt mở bán. Hiện bạn không thể đặt sản phẩm này. Bạn có thể bỏ dòng này để tiếp tục với các sản phẩm còn đủ điều kiện.

Nếu khách được xem chi tiết, hệ thống có thể bổ sung các hạn chế công khai liên quan. Không cần dồn mọi điều kiện vào thông báo đầu tiên và cũng không được khiến khách hiểu rằng sửa một điều kiện là chắc chắn mua được.

### 1.2. Không gom tất cả lỗi vào một loại

| Tình huống | Bản chất cần phân biệt | Cách diễn đạt phù hợp |
|---|---|---|
| Đợt mở bán đã kết thúc | Điều kiện bán đã được xác định là không đạt | Không thể mua trong đợt này |
| Chưa nhập địa chỉ | Chưa có đủ ngữ cảnh để đánh giá phạm vi giao hàng | Cần chọn địa chỉ để kiểm tra |
| Dịch vụ kiểm tra tồn tạm không phản hồi | Kết quả chưa xác định do hệ thống | Chưa thể xác nhận số lượng, thử lại |
| Mã giảm giá không áp dụng cho sản phẩm | Không đủ quyền dùng ưu đãi, chưa chắc mất quyền mua sản phẩm | Có thể mua theo giá hiện hành nếu khách đồng ý |
| Thanh toán đã bị từ chối | Vấn đề ở bước thanh toán, không tự động là sản phẩm không được bán | Cần xử lý phương thức thanh toán theo trạng thái đơn |
| Tồn hiển thị trên trang sản phẩm chưa được giữ | Dữ liệu tham khảo tại thời điểm xem | Kiểm tra lại trước khi xác nhận |

Bài toán ưu tiên giải thích không được xóa các khác biệt này. “Không đủ điều kiện”, “chưa biết có đủ điều kiện” và “đủ điều kiện nhưng chưa giữ được hàng” dẫn tới các hành động khác nhau.

## 2. Tách quyết định bán khỏi cách giải thích

Một quyết định nên có hai lớp rõ ràng.

**Lớp quyết định** trả lời: với ngữ cảnh hiện tại, dòng hàng có được phép đi tiếp không? Quyết định này dựa trên các điều kiện bắt buộc, không phụ thuộc lý do nào được chọn làm tiêu đề.

**Lớp giải thích** trả lời: người xem được biết điều gì, thấy điều nào trước và có thể làm gì? Lớp này áp dụng chính sách hiển thị, quyền truy cập và thứ tự giải thích lên kết quả đã được đánh giá.

Ví dụ, cả điều kiện vùng bán và hạn mức mua đều không đạt. Dù giao diện chọn “Địa chỉ không được hỗ trợ” làm lý do chính, hệ thống vẫn phải giữ kết quả hạn mức mua. Đổi địa chỉ không được tự động bỏ qua hạn mức.

Không dùng quy tắc sau:

```text
Kiểm tra tồn trước; thấy không đạt thì dừng và nói hết hàng.
```

Thay vào đó, đặc tả ở mức nghiệp vụ:

```text
1. Xác định các điều kiện áp dụng và dữ kiện có thể đánh giá an toàn.
2. Thu nhận kết quả đạt / không đạt / cần bổ sung / chưa xác định.
3. Quyết định có được tiếp tục, cần thêm dữ kiện hay phải tạm dừng.
4. Lọc các lý do được phép công bố cho người xem này.
5. Chọn lý do chính và lý do bổ sung theo chính sách đã thống nhất.
6. Gắn hành động có ích, không hứa hẹn vượt quá kết quả đã xác nhận.
```

Không nhất thiết phải gọi mọi dịch vụ để “kiểm tra hết” trong mọi trường hợp. Một điều kiện chặn đã đủ kết luận có thể khiến việc gọi các dịch vụ còn lại không cần thiết. Khi đó phải ghi các điều kiện còn lại là **chưa đánh giá**, không bịa thành đạt hoặc không đạt, và không thông báo rằng đã kiểm tra đầy đủ.

Nếu một bước là cổng bảo vệ thông tin, việc kiểm tra phía sau có thể bị cấm trước khi cổng đó đạt. Ví dụ, người dùng chưa được xác thực không được nhận chi tiết hạn mức riêng của tài khoản chỉ để làm đầy danh sách lý do.

Sơ đồ dưới đây tách đường ra quyết định khỏi đường trình bày. Việc tra kết quả cũ phải xác nhận đúng chủ thể và quyền xem đơn, không chỉ dựa vào việc biết mã yêu cầu. Nhánh gửi lại chỉ tra kết quả trong đúng phạm vi chống trùng đã thỏa thuận; yêu cầu có nội dung khác không được đi đường tắt này.

```mermaid
flowchart TD
    A["Nhận yêu cầu và kiểm tra quyền truy cập"] --> B{"Đúng bản gửi lại đã có kết quả?"}
    B -->|Có| C["Trả kết quả đã lưu; không tạo thêm cam kết"]
    B -->|Không| N{"Mã cũ nhưng nội dung khác?"}
    N -->|Có| O["Trả xung đột; không tạo cam kết mới"]
    N -->|Không| D["Kiểm tra quyền và phụ thuộc dữ kiện"]
    D --> E["Thu nhận các trạng thái kiểm tra theo từng dòng"]
    E --> F{"Có chặn chắc chắn hoặc kiểm tra bắt buộc chưa xong?"}
    F -->|Có| G["Không xác nhận mua; lưu phạm vi và trạng thái thực"]
    F -->|Không| H["Kiểm tra và giữ tồn tại điểm chốt quyền"]
    H --> I{"Giữ tồn hợp lệ thành công?"}
    I -->|Không| G
    I -->|Có| J["Chốt đúng dòng và tổng khách đã xác nhận"]
    G --> K["Ánh xạ và lọc lý do theo quyền công bố"]
    K --> L["Xếp thứ tự; chọn lý do chính và hành động"]
    L --> M["Khách sửa ngữ cảnh hoặc dừng mua"]
    M -->|Lần thử mới hợp lệ| A
```

Giữ tồn và chốt đơn ở nhánh thành công cần cơ chế nhất quán của hệ thống; sơ đồ không cho phép xác nhận đơn trước rồi mới phát hiện tồn không đủ. Nếu đã giữ tạm nhưng không chốt được đúng nội dung khách xác nhận, phải xử lý giải phóng theo chính sách, không âm thầm tạo một đơn khác.

## 3. Xác định đơn vị đánh giá trước khi xếp thứ tự

Một lý do chỉ có nghĩa khi biết nó thuộc đối tượng nào. Cùng câu “không đủ điều kiện” có thể áp dụng cho sản phẩm, một dòng giỏ hàng hoặc toàn bộ lần đặt hàng.

| Phạm vi | Ví dụ điều kiện | Dữ kiện đặc trưng | Hệ quả thường gặp |
|---|---|---|---|
| Sản phẩm/biến thể | Ngừng bán một biến thể cụ thể | Mã biến thể, trạng thái danh mục | Không mua được đúng biến thể đó |
| Kênh bán | Chỉ bán tại cửa hàng, không bán trực tuyến | Kênh đang truy cập | Chuyển kênh nếu có phương án hợp lệ |
| Khách hàng | Hạng thành viên hoặc hạn mức mua | Tài khoản và phiên chính sách | Đăng nhập, kiểm tra quyền hoặc giảm số lượng |
| Dòng giỏ hàng | Số lượng yêu cầu vượt khả dụng | Biến thể, số lượng, tồn khả dụng | Sửa hoặc bỏ đúng dòng |
| Nhóm giao hàng | Một nhóm hàng không phục vụ địa chỉ | Địa chỉ, kho, phương án giao | Đổi địa chỉ hoặc tách nhóm nếu được hỗ trợ |
| Toàn bộ lần đặt hàng | Chưa hoàn tất dữ kiện bắt buộc | Phiên bản giỏ và thông tin xác nhận | Chưa thể xác nhận đơn |

**Quy tắc quan trọng:** sản phẩm A bị chặn không làm sản phẩm B tự nhiên mất điều kiện mua. Nếu chính sách cho phép mua phần còn lại, giải thích rõ dòng nào cần xử lý và dòng nào vẫn có thể tiếp tục. Nếu đơn bắt buộc có đủ một bộ sản phẩm hoặc cùng một nhóm giao, chỉ rõ quan hệ phụ thuộc này thay vì gán lỗi cho mọi dòng.

Đồng thời cần phân biệt:

- Không có hàng tại kho đang xét với không có hàng trong mọi phương án phục vụ hợp lệ.
- Một biến thể ngừng bán với toàn bộ sản phẩm ngừng bán.
- Số lượng 3 không được mua với số lượng 1 cũng không được mua.
- Ưu đãi không còn hợp lệ với sản phẩm không còn được bán.

Thứ tự giải thích sai thường bắt đầu từ phạm vi đánh giá sai.

## 4. Thiết kế chính sách ưu tiên giải thích

### 4.1. Lập danh mục lý do có cấu trúc

Đừng chỉ lưu câu thông báo. Mỗi lý do nên có mã ổn định và các thuộc tính phục vụ quyết định, hiển thị, kiểm thử.

| Thuộc tính | Ý nghĩa |
|---|---|
| `reason_code` | Mã nghiệp vụ ổn định, không phụ thuộc câu chữ |
| `scope` | Sản phẩm, biến thể, dòng, nhóm giao hoặc lần đặt hàng |
| `evaluation_state` | Không đạt, cần bổ sung, chưa xác định hoặc chưa đánh giá |
| `blocking_effect` | Chặn mua, chặn xác nhận, chỉ ảnh hưởng ưu đãi hoặc cảnh báo |
| `disclosure_class` | Được công khai, chỉ cho chủ tài khoản, chỉ nội bộ |
| `display_group` và `display_rank` | Nhóm và độ ưu tiên giải thích đã được phê duyệt |
| `next_action` | Hành động hữu ích cho đúng tình huống |
| `context_version` | Ngữ cảnh, giỏ hoặc chính sách dùng khi đánh giá |
| `evaluated_at` | Thời điểm đánh giá, dùng để nhận biết dữ liệu cũ |

Không cần phơi bày toàn bộ các trường này trên giao diện. Đây là mô hình giúp người phân tích đặc tả rõ điều hệ thống phải làm.

### 4.2. Xếp theo ý nghĩa nghiệp vụ, không theo nơi phát sinh lỗi

Không có một thứ tự mặc định đúng cho mọi cửa hàng. Đội nghiệp vụ phải phê duyệt chính sách phù hợp từng nhóm hàng và kênh bán. Một thứ tự minh họa cho các lý do **được phép công bố và đã được xác định** là:

| Ưu tiên minh họa | Nhóm lý do | Vì sao nên giải thích sớm | Hành động điển hình |
|---|---|---|---|
| 1 | Không thể bán sản phẩm/biến thể trong ngữ cảnh hiện tại | Các chỉnh sửa nhỏ khác không giải quyết được | Bỏ dòng, chọn sản phẩm khác hoặc xem kênh được phép |
| 2 | Chưa tới hoặc đã hết thời gian mở bán | Đổi số lượng hay địa chỉ chưa tạo quyền mua | Chờ đúng đợt, xem thông tin đợt khác nếu có |
| 3 | Không phục vụ vùng hoặc phương án nhận hàng | Cần đổi ngữ cảnh phục vụ trước khi hứa số lượng | Đổi địa chỉ hoặc chọn phương án nhận hợp lệ |
| 4 | Không đủ quyền khách hàng hoặc vượt hạn mức | Quyền mua phải được xác nhận đúng tài khoản | Đăng nhập, giảm số lượng hoặc xem điều kiện |
| 5 | Không đủ tồn đáp ứng yêu cầu | Có thể điều chỉnh số lượng nhưng không chắc giải quyết các chặn khác | Giảm số lượng nếu vẫn khả thi, đổi biến thể |
| 6 | Mất quyền dùng một ưu đãi | Có thể vẫn mua nhưng tổng phải trả thay đổi | Xem lại giá và xác nhận lựa chọn |

Đây là **một chính sách minh họa**, không phải quy định pháp lý hoặc danh sách bắt buộc áp dụng cho mọi hệ thống. Chẳng hạn, sản phẩm cần xác minh điều kiện mua có thể có cổng quyền truy cập riêng trước khi cung cấp bất kỳ chi tiết nào.

Chính sách tốt không đơn giản là “lỗi nghiêm trọng nhất luôn đứng trước” hoặc “lỗi dễ sửa nhất luôn đứng trước”. Cần cân bằng ba câu hỏi:

1. Lý do này có đủ chắc chắn và được phép tiết lộ không?
2. Khách sửa lý do này có giúp tiến gần tới một đơn hợp lệ không?
3. Việc giải thích trước có khiến khách hiểu sai rằng các điều kiện khác đã đạt không?

### 4.3. Phân biệt ưu tiên đánh giá và ưu tiên hiển thị

Một dịch vụ tồn trả kết quả trước không có nghĩa lý do tồn phải xuất hiện trước. Thứ tự mạng không được quyết định trải nghiệm khách hàng.

Ngược lại, có thể cần đánh giá quyền xem sản phẩm trước khi đánh giá những điều kiện khác. Đây là cổng nghiệp vụ hoặc bảo mật, không phải chỉ là lựa chọn câu nào dễ đọc hơn.

Nên tách trong đặc tả:

- **Phụ thuộc đánh giá:** điều kiện nào cần dữ kiện hoặc kết quả của điều kiện khác.
- **Quyền công bố:** người xem được nhận nhóm thông tin nào.
- **Ưu tiên giải thích:** trong các lý do có thể công bố, lý do nào đứng trước.

### 4.4. Giải quyết đồng hạng và giữ kết quả ổn định

Nếu hai lý do cùng mức ưu tiên, cần một quy tắc phân xử rõ ràng, chẳng hạn thứ tự cố định theo mã lý do đã công bố trong chính sách. Không dùng thứ tự xuất hiện trong danh sách lỗi, thứ tự dịch vụ phản hồi hay thứ tự ngẫu nhiên của dữ liệu.

Trong cùng phạm vi, với cùng kết quả đánh giá và cùng phiên bản chính sách, lý do chính phải ổn định dù các dịch vụ phản hồi khác thứ tự.

Đối với nhiều dòng, có thể giữ thứ tự dòng trong giỏ để người dùng dễ tìm. Lý do chính của từng dòng vẫn theo chính sách ưu tiên; không nên sắp xếp lại toàn bộ giỏ mỗi lần một lý do thay đổi.

## 5. Chọn thông báo chính, chi tiết và hành động

### 5.1. Một thông báo chính không có nghĩa chỉ có một vấn đề

Có ba lớp trình bày hữu ích:

1. **Tóm tắt ở cấp giỏ:** “Có 2 dòng cần xử lý trước khi đặt hàng.” Số dòng chỉ tính trên những dòng mà khách được phép biết và thực sự cần xử lý.
2. **Lý do chính tại từng dòng:** giải thích chặn quan trọng nhất theo chính sách.
3. **Chi tiết bổ sung:** các lý do công khai khác, các điều kiện chưa xác định và điều kiện cần kiểm tra lại sau khi khách sửa giỏ.

Không nên đặt “hết hàng” ở đầu trang nhưng “ngừng bán” tại dòng mà không giải thích quan hệ. Bản tóm tắt phải được suy ra từ cùng một quyết định với chi tiết, không được chạy một logic riêng thiếu điều kiện.

### 5.2. Không đưa hành động vô ích lên đầu

Nếu sản phẩm đã ngừng bán, nút “Giảm còn 1” thường gây hiểu nhầm dù giảm số lượng là một thao tác hợp lệ. Hành động chính nên là bỏ dòng hoặc tìm sản phẩm khác.

Nếu sản phẩm còn mở bán, khách được mua tối đa 2 và yêu cầu 3, trong khi tồn đủ 10, nút “Giảm còn 2” có ý nghĩa. Nếu tồn chỉ đủ 1, không được đề xuất 2 như một số lượng chắc chắn mua được. Có thể nói “Giảm số lượng và kiểm tra lại”; chỉ đề xuất 1 khi dữ kiện đủ mới và các điều kiện liên quan cho phép, kèm việc kiểm tra lại trước khi đặt.

**Đề xuất sửa không phải cam kết giữ hàng.** Hai khách có thể cùng được đề xuất 1 sản phẩm nhưng chỉ một khách giữ chỗ thành công khi tồn chỉ còn 1.

### 5.3. Dữ kiện chưa đủ và sự cố kỹ thuật cần câu chữ riêng

Nếu chưa có địa chỉ, đừng nói “không giao được đến địa chỉ của bạn”. Câu đúng là “Chọn địa chỉ để kiểm tra khả năng giao hàng”.

Nếu kiểm tra tồn chưa thành công, đừng chuyển thành “hết hàng”. Câu đúng là “Chưa thể xác nhận số lượng có thể mua. Vui lòng thử lại”. Nếu đồng thời đã biết sản phẩm ngừng bán, thông báo ngừng bán có thể là lý do chính; sự cố tồn không được làm mất một kết luận chặn đã chắc chắn.

Ngược lại, khi không có chặn chắc chắn nhưng một kiểm tra bắt buộc chưa hoàn tất, không được kết luận “đủ điều kiện”. Nêu rõ bước còn thiếu hoặc trạng thái tạm dừng.

### 5.4. Những điều không nên công bố

Một số hạn chế liên quan đến kiểm soát nội bộ, kiểm tra tài khoản hoặc đối tác không nên được tiết lộ chi tiết. Chính sách cần chỉ ra mã công khai thay thế, chẳng hạn “Hiện chưa thể xử lý yêu cầu mua này”, cùng kênh hỗ trợ thích hợp nếu có.

Phải lọc và ánh xạ các lý do nhạy cảm **trước khi** xếp thứ tự hiển thị. Không cho khách suy ra thông tin bị hạn chế qua số lượng lý do, mức ưu tiên, tên nhóm nội bộ, chênh lệch câu chữ hoặc đường dẫn hành động.

Nhân viên hỗ trợ có thể có quyền xem chẩn đoán chi tiết hơn khách hàng, nhưng cũng chỉ trong phạm vi nhiệm vụ. Không đưa toàn bộ kết quả nội bộ vào phản hồi công khai rồi chỉ ẩn bằng giao diện.

## 6. Bảng quyết định cho các tổ hợp thường gặp

Các mã dưới đây là ví dụ trong phạm vi bài học, không phải mã chuẩn của một nền tảng cụ thể.

| Kết quả đã biết trên một dòng | Lý do chính theo chính sách minh họa | Chi tiết/hành động cần lưu ý |
|---|---|---|
| `SALE_ENDED` + `OUT_OF_STOCK` | Đợt mở bán đã kết thúc | Không khuyên chờ hàng về như cách chắc chắn để mua |
| `AREA_UNSUPPORTED` + `QUANTITY_LIMIT_EXCEEDED` | Địa chỉ hiện tại không được hỗ trợ | Có thể nêu thêm hạn mức; đổi địa chỉ xong phải kiểm tra lại |
| `QUANTITY_LIMIT_EXCEEDED` + `INSUFFICIENT_STOCK` | Vượt hạn mức mua | Không đề xuất số lượng vượt tồn; không hứa sửa một lỗi là xong |
| `VARIANT_DISABLED` + `PROMOTION_INELIGIBLE` | Biến thể hiện không được bán | Không dẫn khách tới thao tác nhập lại mã ưu đãi |
| Chỉ `PROMOTION_INELIGIBLE`, mua thường vẫn hợp lệ | Ưu đãi không còn áp dụng | Hiển thị tổng phải trả mới và lấy xác nhận phù hợp trước đặt hàng |
| `ADDRESS_REQUIRED`, chưa kiểm tra vùng | Cần chọn địa chỉ | Không ghi nhận vùng phục vụ là đạt hoặc không đạt |
| Tồn chưa xác định, mọi kiểm tra khác đạt | Chưa thể xác nhận số lượng | Chưa xác nhận đặt hàng, có thể cho thử lại |
| `SALE_ENDED`, kiểm tra tồn chưa xác định | Đợt mở bán đã kết thúc | Không biến thành thông báo lỗi kỹ thuật chung làm che lý do chắc chắn |
| Lý do nội bộ không được công bố + lý do công khai | Theo chính sách ánh xạ công khai | Không tiết lộ sự tồn tại hay mức ưu tiên của lý do nội bộ |

Bảng quyết định cần ghi rõ điều kiện nào đã được đánh giá, điều kiện nào không áp dụng và điều kiện nào chưa kiểm tra. Ô trống không được mặc nhiên hiểu là đạt.

Một chặn đã biết không cho phép bỏ qua các kiểm tra bắt buộc ở lần xác nhận mới. Khách sửa giỏ, đổi tài khoản hoặc đổi địa chỉ thì đây là ngữ cảnh mới, phải đánh giá theo dữ kiện mới thay vì chỉ xóa câu thông báo cũ.

## 7. Giữ nhất quán từ trang sản phẩm đến xác nhận đơn

### 7.1. Cùng nguyên tắc, khác mức dữ kiện

Trên trang sản phẩm, hệ thống có thể chưa biết tài khoản, địa chỉ hoặc số lượng mua. Ở giỏ, các dữ kiện này đã rõ hơn. Khi xác nhận đơn, cần quyết định dựa trên phiên bản giỏ và kết quả kiểm tra đủ mới.

Vì vậy, nhất quán không có nghĩa mọi màn hình luôn hiển thị đúng một câu. Nhất quán nghĩa là:

- Không đưa ra các kết luận trái nhau trên cùng ngữ cảnh và cùng thời điểm đánh giá.
- Giải thích được vì sao kết quả thay đổi khi có thêm hoặc thay đổi dữ kiện.
- Không dùng kết quả trang sản phẩm như quyền đặt hàng đã được bảo đảm.
- Không tái sử dụng hạn mức của tài khoản cũ khi khách đổi tài khoản.
- Dùng cùng mã lý do và cùng phiên bản chính sách cho những phần cùng biểu diễn một quyết định.

Ví dụ, trang sản phẩm có thể ghi “Chọn địa chỉ để kiểm tra giao hàng”. Sau khi chọn địa chỉ A, dòng giỏ có thể ghi “Sản phẩm chưa hỗ trợ giao đến địa chỉ này”. Đây là kết quả được bổ sung dữ kiện, không phải mâu thuẫn.

### 7.2. Thời gian mở bán phải có ranh giới rõ

Trong ví dụ giả định, đợt bán có hiệu lực từ 09:00 đến trước 10:00 theo múi giờ đã cấu hình. Cần thống nhất:

- Mốc bắt đầu được tính là đã mở bán.
- Mốc kết thúc không còn thuộc đợt bán nếu quy ước là khoảng nửa mở `[bắt đầu, kết thúc)`.
- Đồng hồ quyết định là đồng hồ của hệ thống có thẩm quyền, không phải đồng hồ trên máy khách.
- Thêm vào giỏ trước khi hết thời gian không mặc nhiên tạo quyền đặt sau khi hết giờ.
- Nếu giữ chỗ hoặc đơn đã được tạo trước mốc kết thúc, quyền tiếp tục được quyết định bởi chính sách giữ chỗ/đơn đã công bố, không suy ra chỉ từ thông báo trang sản phẩm.

Các con số trên chỉ là dữ kiện minh họa. Mỗi cửa hàng cần ghi rõ múi giờ, ranh giới và sự kiện nào chốt quyền mua.

### 7.3. Tồn cuối cùng: giải thích không được thay cho kiểm soát đồng thời

Giả sử còn 1 sản phẩm. Khách A và B đều có kết quả kiểm tra đủ điều kiện ở giỏ. Khi cả hai xác nhận:

1. Việc giữ chỗ phải kiểm soát để không giữ vượt số lượng khả dụng.
2. Một khách có thể giữ chỗ thành công; khách còn lại nhận kết quả không thể đáp ứng số lượng ở lần xác nhận đó.
3. Giải thích của khách thất bại phải dựa trên kết quả mới, không tiếp tục dùng “có thể mua” đã hiển thị ở giỏ.
4. Nếu đồng thời phát hiện một chặn khác như đợt bán đã kết thúc, chọn lý do chính theo chính sách, nhưng không được tạo giữ chỗ hoặc đơn trái với quyết định cuối cùng.

Thứ tự lý do không quyết định ai thắng sản phẩm cuối. Cơ chế giữ chỗ và sự kiện chốt quyền mua mới giải quyết bài toán đó.

### 7.4. Gửi lại yêu cầu không được tạo thêm kết quả mua

Khách có thể bấm lại hoặc ứng dụng có thể gửi lại cùng một yêu cầu sau khi mất kết nối. Cần thống nhất ý nghĩa của định danh yêu cầu chống xử lý trùng:

- Nếu cùng yêu cầu đã tạo đơn thành công, lần gửi lại phải trả về kết quả của đơn đó theo chính sách, không đánh giá như một lần mua mới rồi báo “hết hàng” vì chính đơn trước đã giữ sản phẩm cuối.
- Nếu yêu cầu cũ kết thúc ở kết quả bị chặn, cách trả lại hoặc đánh giá lại phải được đặc tả rõ. Khi khách đổi số lượng, địa chỉ hoặc phiên bản giỏ, không được coi đó là bản sao hoàn toàn của yêu cầu cũ.
- Không dùng mã lý do chính làm định danh yêu cầu. Lý do có thể thay đổi mà yêu cầu nghiệp vụ vẫn cần được nhận diện đúng.
- Một lần thử mới hợp lệ phải đánh giá dữ kiện hiện tại; không tái sử dụng một kết quả “được mua” cũ ngoài phạm vi hiệu lực.

Mục đích là vừa tránh tạo đơn/giữ chỗ trùng, vừa tránh khiến khách hiểu nhầm một đơn đã thành công thành đơn bị từ chối.

## 8. Sản phẩm mẫu: giải thích và xử lý giỏ nhiều dòng đến sau mua

### 8.1. Dữ kiện

Tại thời điểm kiểm tra, khách đã đăng nhập và chọn địa chỉ H. Giỏ có ba dòng độc lập; cửa hàng cho phép bỏ các dòng bị chặn để mua phần còn lại. Chưa tạo giữ chỗ.

| Dòng | Yêu cầu | Điều kiện đã biết |
|---|---|---|
| L1, bộ quà S | 3 bộ | Đợt bán đã kết thúc; H ngoài vùng phục vụ; hạn mức còn lại 2; tồn khả dụng 1 |
| L2, áo M màu xanh | 2 chiếc | Còn mở bán; H được hỗ trợ; hạn mức còn lại 5; tồn khả dụng 1 |
| L3, bình nước N | 1 chiếc | Đủ điều kiện mua; giá hiện hành 120.000 đồng; ưu đãi dự kiến giảm 20.000 đồng không còn áp dụng |

Đây là tình huống học tập tự đặt. Giá và ưu đãi chỉ dùng để làm rõ sự khác nhau giữa quyền mua và quyền hưởng giá ưu đãi; không bao gồm thuế, phí hoặc chính sách khác ngoài dữ kiện đã cho.

### 8.2. Kết quả phù hợp

**Tóm tắt:** có 2 dòng đang chặn việc xác nhận toàn bộ giỏ. Một dòng khác cần khách xem lại giá nếu trước đó họ dựa trên giá ưu đãi.

- **L1:** lý do chính “Bộ quà S đã kết thúc đợt mở bán”. Hành động chính “Bỏ dòng này”. Không hướng dẫn giảm về 1 như cách chắc chắn tiếp tục mua.
- **L2:** lý do chính “Hiện chưa đủ số lượng 2 chiếc”. Có thể đề nghị giảm số lượng và kiểm tra lại. Việc hiện còn 1 không phải bảo đảm giữ được 1.
- **L3:** không gán trạng thái sản phẩm bị cấm mua. Hiển thị giá 120.000 đồng thay vì mức kỳ vọng 100.000 đồng và thông báo ưu đãi không còn áp dụng. Cần bảo đảm khách thấy và chấp nhận tổng phải trả theo quy trình xác nhận của cửa hàng.

Nếu khách bỏ L1, giảm L2 còn 1, giữ L3 và xác nhận giá mới, hệ thống phải kiểm tra lại L2 và các điều kiện liên quan trước khi tạo đơn. Không được chỉ kiểm tra rằng khách đã bấm các nút được đề xuất.

### 8.3. Bộ đầu ra hoàn chỉnh để bàn giao phát triển và kiểm thử

Bổ sung dữ kiện cho nhánh mua thành công: L2 có đơn giá 200.000 đồng/chiếc; L3 có đơn giá 120.000 đồng/chiếc; không còn ưu đãi nào sau khi sửa giỏ. Không có phí giao, thuế tách riêng hoặc nguồn tiền khác. Chính sách mẫu P7 xếp hết đợt bán trước vùng phục vụ, hạn mức rồi tồn; các lý do trong ba dòng này đều được phép công bố. Ngữ cảnh ban đầu là giỏ G17. Khách chủ động bỏ L1, giảm L2 còn 1 và xác nhận tổng mới ở G18. Hệ thống chỉ chấp nhận toàn bộ G18, không tự mua một phần nếu một dòng thất bại. Giả định ở nhánh chính: các kiểm tra còn lại đạt, giữ được một M và một N tại điểm chốt; thanh toán đúng 320.000 đồng thành công. Chính sách sau mua của tình huống cho phép trả M đã giao nếu được tiếp nhận và kiểm tra đạt; N không được trả trong yêu cầu này.

| Mốc / đầu vào | Quyết định và lý do công khai | Hành động và dữ liệu đầu ra bắt buộc |
|---|---|---|
| Đánh giá G17: L1 yêu cầu 3 S | L1 bị chặn, lý do chính `SALE_ENDED`; lý do bổ sung vùng, hạn mức và tồn theo P7 | Hiển thị bỏ L1; không tạo giữ chỗ S, không đề nghị giảm số lượng là đủ để mua |
| Đánh giá G17: L2 yêu cầu 2 M | L2 bị chặn do không đủ 2; thông tin còn 1 chỉ là dữ kiện tại lúc kiểm tra | Khách được sửa số lượng rồi kiểm tra lại; chưa có cam kết giữ chiếc cuối |
| Đánh giá G17: L3 yêu cầu 1 N | Được mua nhưng ưu đãi 20.000 đồng không còn áp dụng | Trình bày 120.000 đồng thay mức kỳ vọng 100.000 đồng; không gán lỗi cấm bán cho N |
| Khách xác nhận G18: L2 = 1, L3 = 1 | Đánh giá lại quyền mua, giá và tồn; tổng là 200.000 + 120.000 = 320.000 đồng | Lưu lựa chọn bỏ S, lượng M đã sửa, tổng 320.000 đồng và phiên bản giỏ; L1 không còn là chặn của G18 |
| Yêu cầu R901 cho đúng G18 | Tại điểm chốt, giữ thành công 1 M và 1 N; chấp nhận đơn D901 | Lưu liên kết R901–G18–P7–D901 và kết quả giữ; các lần thu tiền chỉ thuộc đúng D901 |
| Mất phản hồi, khách gửi lại R901 cùng nội dung | Trả D901 đã thành công trong phạm vi hiệu lực chống trùng | Không đánh giá thành lần mua mới rồi báo hết M; không thêm đơn, giữ tồn hoặc khoản thu |
| Thanh toán đã xác nhận và hai dòng đã giao; M sau đó ngừng bán mới | Quyết định mở bán hiện tại không viết lại giao dịch D901 | Dòng M thực trả 200.000 đồng; N thực trả 120.000 đồng; tổng đã thu 320.000 đồng |
| Khách trả 1 M, được tiếp nhận và kiểm tra đạt theo chính sách mẫu | Một nghĩa vụ hoàn cho dòng M: 200.000 đồng; N vẫn đã giao và được giữ lại | Lập mã hoàn RF901 cho đúng nghĩa vụ; chỉ nói hoàn thành sau xác nhận bên thanh toán. Tổng hoàn thành 200.000 đồng, giá trị hàng khách giữ 120.000 đồng; yêu cầu trả lặp không sinh nghĩa vụ mới |

Đầu ra này cần kèm mã lý do theo từng dòng, phiên bản quyết định, nội dung công khai và bằng chứng xác nhận tổng mới; không chỉ là bộ câu thông báo. Nếu khoản hoàn còn đang xử lý, số đã hoàn thành vẫn chưa tăng lên 200.000 đồng và khách được báo đúng trạng thái đang xử lý, không khẳng định đã nhận tiền.

### 8.4. Vì sao thiết kế như vậy và nhánh ngoại lệ

1. **Tách quyền mua khỏi giải thích:** L1 không trở thành hợp lệ chỉ vì thay câu thông báo hoặc giảm còn 1. Cùng quyết định G17 phải cho cùng thứ tự lý do P7 dù dịch vụ trả về khác thứ tự.
2. **Tách chặn bán khỏi mất ưu đãi:** L3 vẫn được mua; điều thay đổi là từ mức kỳ vọng 100.000 đồng sang thực trả 120.000 đồng. Chốt G18 với 320.000 đồng sau xác nhận ngăn việc tự thu thêm 20.000 đồng.
3. **Gắn kết quả với ngữ cảnh và định danh:** R901 nhận diện đúng G18, còn mã `SALE_ENDED` chỉ là lý do. Nhờ vậy gửi lại kết quả thành công không bị hiểu thành giao dịch mới; dùng R901 nhưng đổi số lượng phải bị phát hiện xung đột nội dung, không tự tạo đơn khác.
4. **Giữ quyết định sau mua độc lập:** Việc M ngừng bán mới không làm khoản hoàn 200.000 đồng biến mất và không làm N mất trạng thái đã giao. Tính tiền từ dòng đã chốt giúp đối chiếu 320.000 = 200.000 hoàn + 120.000 giữ lại khi hoàn đã thành công.

**Ngoại lệ chiếc cuối:** nếu người khác giữ chiếc M cuối trước khi R901 chốt, nhánh chính không xảy ra. Không có D901 thành công cho G18, không thu 320.000 đồng, và mọi giữ tạm cho N phải được giải phóng theo chính sách khi không chốt toàn giỏ. Trả kết quả mới cho L2; nếu lúc này M cũng đã hết đợt bán thì `SALE_ENDED` đứng trước thiếu tồn theo P7. Không tự tạo đơn chỉ có N với 120.000 đồng. Muốn mua N riêng, khách phải chủ động sửa giỏ, xác nhận tổng và tạo lần thử mới. Chính sách chống trùng của ví dụ lưu kết quả từ chối đã hoàn tất cho R901; gửi lại nguyên yêu cầu trả kết quả đó, không lén biến thành lần mua mới. Giỏ đã đổi dùng định danh lần thử mới. Đây là hợp đồng của ví dụ, không suy ra mọi nền tảng đều lưu mọi lỗi theo cùng cách.

## 9. Đặc tả tiêu chí nghiệm thu có thể kiểm chứng

Nên kiểm chứng cả kết quả quyết định lẫn phần giải thích, thay vì chỉ so khớp một chuỗi thông báo.

### AC1. Nhiều chặn trên cùng một dòng

**Cho trước** một dòng đồng thời hết đợt bán, ngoài vùng phục vụ và không đủ tồn; các lý do này được công bố cho khách; chính sách quy định hết đợt bán đứng trước hai lý do kia.

**Khi** đánh giá dòng để xác nhận đơn,

**Thì** dòng không được phép tiếp tục; mã lý do chính là hết đợt bán; chi tiết không mâu thuẫn; không tạo giữ chỗ hoặc đơn dựa trên việc sửa riêng số lượng; hành động chính không hứa giảm số lượng sẽ mua được.

### AC2. Thứ tự phản hồi không đổi thứ tự giải thích

**Cho trước** cùng dữ kiện, cùng kết quả đánh giá và cùng phiên bản chính sách,

**Khi** kiểm tra tồn, vùng bán và thời gian trả kết quả theo các thứ tự khác nhau,

**Thì** kết quả cuối cùng có cùng lý do chính và cùng thứ tự lý do bổ sung. Nếu có hiển thị trạng thái đang kiểm tra, trạng thái đó không được trình bày như kết luận cuối đã chắc chắn.

### AC3. Chưa có địa chỉ

**Cho trước** chưa chọn địa chỉ và kiểm tra vùng cần địa chỉ,

**Khi** hiển thị tình trạng dòng,

**Thì** yêu cầu chọn địa chỉ hoặc ghi chưa xác định; không nói địa chỉ không được hỗ trợ; không đánh dấu kiểm tra vùng là đạt. Nếu đồng thời có một chặn công khai đã chắc chắn, thông báo chính tuân theo chính sách đã phê duyệt cho tổ hợp đó.

### AC4. Điều kiện bắt buộc chưa xác định

**Cho trước** không có chặn chắc chắn nhưng chưa xác nhận được tồn do kiểm tra tạm lỗi,

**Khi** khách xác nhận đơn,

**Thì** không thông báo hết hàng như một sự thật; không kết luận đủ điều kiện; không tạo xác nhận thành công mà thiếu bước bắt buộc; đưa ra hành động thử lại phù hợp.

### AC5. Nhiều người cùng mua sản phẩm cuối

**Cho trước** còn 1 sản phẩm, hai khách đều thấy đủ điều kiện trước khi giữ chỗ,

**Khi** hai yêu cầu xác nhận được xử lý đồng thời,

**Thì** tổng số lượng giữ chỗ thành công không vượt 1; bên không thành công nhận giải thích dựa trên quyết định mới nhất; không giữ thông báo “đủ hàng” cũ; không phát sinh cam kết mua chỉ từ thông báo ở giỏ.

### AC6. Gửi lại yêu cầu đã thành công

**Cho trước** một yêu cầu đã tạo đơn và giữ sản phẩm cuối nhưng phản hồi tới máy khách bị mất,

**Khi** máy khách gửi lại đúng yêu cầu chống trùng theo hợp đồng nghiệp vụ,

**Thì** nhận lại kết quả đơn đã tạo; không tạo đơn thứ hai; không báo thất bại chỉ vì tồn hiện tại đã bị chính đơn đó giữ hết.

### AC7. Ưu đãi không hợp lệ nhưng sản phẩm vẫn được mua

**Cho trước** sản phẩm còn đủ điều kiện mua nhưng không còn quyền dùng ưu đãi,

**Khi** khách xem lại giỏ,

**Thì** phân biệt thay đổi ưu đãi với chặn bán; thể hiện giá và tổng phải trả mới theo đúng phạm vi; không tự tạo đơn với số tiền khác điều khách được yêu cầu xác nhận.

### AC8. Nhiều dòng và mua phần còn lại

**Cho trước** một dòng bị ngừng bán, các dòng khác hợp lệ và chính sách cho mua phần còn lại,

**Khi** khách bỏ đúng dòng bị chặn và yêu cầu xác nhận,

**Thì** đánh giá lại giỏ còn lại; không giữ lý do ngừng bán của dòng đã bỏ làm chặn toàn giỏ; không âm thầm thêm hoặc xóa các dòng khác.

### AC9. Lý do có giới hạn công bố

**Cho trước** kết quả nội bộ có lý do nhạy cảm,

**Khi** khách và nhân viên được phân quyền khác nhau xem quyết định,

**Thì** mỗi bên chỉ nhận mức chi tiết được phép; phản hồi công khai, số lượng lý do và hành động không làm lộ mã hoặc thông tin nội bộ; cả hai cách nhìn không làm thay đổi quyền mua thực tế.

### AC10. Sau mua không dùng lại ưu tiên mở bán để giảm quyền lợi

**Cho trước** đơn đã được chốt hợp lệ, sau đó sản phẩm ngừng bán và khách trả một phần đơn,

**Khi** xử lý yêu cầu đổi trả/hoàn tiền,

**Thì** không dùng lý do ngừng bán hiện tại để tự phủ nhận quyền trả hoặc tự sửa giá đã chốt. Số lượng đủ điều kiện trả và số tiền hoàn được xác định theo từng dòng, phân bổ giá/ưu đãi đã chốt và chính sách sau mua tương ứng. Bài toán này có quyết định riêng, không tái dùng máy móc thứ tự giải thích điều kiện mở bán.

## 10. Dấu vết nghiệp vụ để giải thích được một quyết định

Một quyết định có thể thay đổi sau vài giây do tồn, thời gian hoặc việc đổi địa chỉ. Nếu chỉ lưu câu “không thể mua”, nhân viên khó giải thích vì sao khách thấy thông báo đó.

Bản ghi phục vụ đối soát nên nhận diện được:

- Phiên bản giỏ, dòng và biến thể liên quan.
- Thời điểm đánh giá và phiên bản chính sách ưu tiên.
- Trạng thái từng kiểm tra đã dùng, kể cả chưa xác định hoặc chưa đánh giá.
- Mã lý do nội bộ được phép lưu theo quyền truy cập, mã lý do công khai và lý do chính đã trình bày.
- Dữ kiện cần thiết để tái dựng quyết định, như số lượng yêu cầu và phiên bản nguồn đánh giá; không lưu tràn lan thông tin cá nhân.
- Định danh yêu cầu và kết quả giữ chỗ/đơn nếu có, để phân biệt gửi lại với lần mua mới.

Không cần ghi toàn bộ địa chỉ hoặc dữ liệu tài khoản nhạy cảm vào mọi dòng log. Thời hạn lưu, quyền xem và mức chi tiết phải theo chính sách dữ liệu của hệ thống.

Việc đổi câu chữ không nên làm đổi mã lý do. Việc đổi thứ tự ưu tiên là đổi chính sách và cần có phiên bản để giải thích những quyết định trước đó. Không dùng chính sách mới để giả định khách trong quá khứ đã nhìn thấy thông báo theo thứ tự mới.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Toàn giỏ chỉ ghi “Sản phẩm hết hàng” | Không biết dòng nào; che lý do hết đợt của L1; bỏ sót thay đổi ưu đãi L3 | Tóm tắt số dòng cần xử lý rồi gắn mã và lý do chính vào đúng L1/L2; thông báo giá mới riêng ở L3 |
| Chỉ thông báo ưu đãi của L3 vì dịch vụ giá trả về trước | Thứ tự phản hồi kỹ thuật lấn át các chặn mua đã xác định | Chốt tập trạng thái cho cùng ngữ cảnh, lọc quyền rồi xếp theo phiên bản P7; kiểm thử hoán vị thứ tự phản hồi |
| Tự giảm L1 và L2 còn 1 rồi tạo đơn | Tự đổi yêu cầu mua; L1 vẫn hết đợt; tồn L2 chưa được giữ | Trình bày đề xuất, lấy lựa chọn của khách, đánh giá lại và giữ tồn ở điểm chốt; không sửa số lượng thay khách |
| Báo “Sửa số lượng là có thể đặt” | Không đúng với L1 và không bảo đảm tồn L2 | Nêu điều kiện còn chặn và dùng “kiểm tra lại”; với L1 hết đợt, hành động chính là bỏ dòng hoặc chọn sản phẩm khác |
| Giữ nguyên giá 100.000 đồng của L3 chỉ để thông báo nhất quán | Nhất quán câu chữ không cho phép áp dụng ưu đãi không còn hợp lệ | Hiển thị 120.000 đồng, tính lại tổng đúng giỏ mới và lấy xác nhận; bảo toàn giá đã chốt cho giao dịch cũ là quyết định khác |
| Tự xóa L1 khỏi giỏ mà không cho khách biết | Làm thay đổi phạm vi đơn khách định mua mà thiếu minh bạch | Đánh dấu đúng dòng và cho khách chủ động bỏ; ghi lại phiên bản giỏ sau lựa chọn, không làm dòng biến mất âm thầm |

## Bài thực hành

### Bài 1. Chọn thông báo và hành động chính

Một dòng yêu cầu 4 sản phẩm. Tại thời điểm đánh giá:

- Đợt bán còn hiệu lực.
- Địa chỉ không thuộc vùng phục vụ.
- Hạn mức còn lại của tài khoản là 2.
- Tồn khả dụng là 1.
- Theo chính sách của bài tập, thứ tự là vùng phục vụ, hạn mức, rồi tồn.

Hãy xác định lý do chính, lý do có thể bổ sung và một hành động chính. Viết một câu tránh khiến khách hiểu rằng đổi địa chỉ sẽ chắc chắn mua được 4 sản phẩm.

### Bài 2. Thiếu dữ kiện khác gì không đạt?

Khách chưa đăng nhập, chưa chọn địa chỉ. Sản phẩm đang mở bán và tồn tham khảo còn 5. Quyền mua cần xác minh theo tài khoản, phạm vi giao cần địa chỉ.

Có thể hiển thị “đủ điều kiện mua” không? Cần yêu cầu gì trước? Nếu hệ thống không có quyền trả chi tiết hạn mức cho khách chưa đăng nhập thì kết quả công khai nên chứa gì?

### Bài 3. Ưu tiên thông báo không giải quyết đồng thời

Hai khách cùng thêm chiếc cuối vào giỏ và đều thấy đủ điều kiện. Khách A giữ chỗ thành công. Khách B xác nhận sau đó và không còn tồn đáp ứng. Khách A không nhận được phản hồi nên gửi lại đúng yêu cầu đã thành công.

Hãy viết kết quả cần trả cho A và B, đồng thời nêu vì sao không thể dùng cùng một thông báo “hết hàng” cho cả hai.

### Bài 4. Thay đổi ngữ cảnh và hậu quả tài chính

Một khách bỏ dòng bị chặn khỏi giỏ. Dòng đó trước đây giúp giỏ đạt ngưỡng ưu đãi, nên các dòng còn lại không còn được giảm giá. Những dòng còn lại vẫn được mua.

Dữ kiện riêng cho bài này: dòng bị bỏ trị giá 300.000 đồng; giỏ còn 2 sản phẩm V giá 180.000 đồng/chiếc và 1 sản phẩm W giá 240.000 đồng. Chính sách giảm 90.000 đồng cho tiền hàng từ 800.000 đồng; sau khi bỏ dòng, giỏ không còn ưu đãi nào khác. Không có phí giao hoặc thuế tách riêng; chưa tạo đơn hay thu tiền.

Hãy nêu điều cần đánh giá lại, điều cần giải thích và điều không được tự ý thực hiện. Tính tiền từng dòng còn lại và tổng mới; phân biệt quyền mua với giá phải trả sau thay đổi giỏ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Lý do chính là địa chỉ không được phục vụ. Có thể bổ sung hạn mức 2 và việc tồn chưa đáp ứng 4 nếu chính sách cho công bố. Hành động chính là chọn địa chỉ/phương án nhận hợp lệ. Ví dụ: “Địa chỉ này chưa được hỗ trợ cho sản phẩm. Hãy chọn phương án nhận khác; số lượng bạn có thể mua sẽ được kiểm tra lại theo hạn mức và tồn khả dụng.” Không hứa đổi địa chỉ sẽ đủ 4; không đề xuất 2 như số lượng chắc chắn vì tồn đang chỉ có 1 và chưa được giữ.

**Bài 2.** Chưa đủ cơ sở kết luận được mua. Cần xác thực tài khoản và lấy địa chỉ theo quy trình thích hợp, rồi đánh giá các điều kiện phụ thuộc. Chỉ công bố yêu cầu đăng nhập/chọn địa chỉ và thông tin công khai được phép. Không trả hạn mức riêng hoặc coi các điều kiện chưa đánh giá là đạt. Tồn tham khảo 5 không thay thế quyền mua hoặc giữ chỗ.

**Bài 3.** B nhận kết quả chưa thể đáp ứng số lượng ở lần xác nhận này, cùng hành động phù hợp. A nhận lại kết quả của đơn/giữ chỗ đã thành công theo cơ chế chống trùng, không tạo thêm đơn. Tồn hiện tại giảm vì A đã mua không biến kết quả trước của A thành thất bại. Việc ưu tiên lý do không thay thế kiểm soát giữ chỗ.

**Bài 4.** Tiền hàng ban đầu 900.000 đồng đủ ngưỡng; sau khi bỏ dòng 300.000 đồng, dòng V là 2 × 180.000 = 360.000 đồng, dòng W là 240.000 đồng; tổng còn 600.000 đồng nên không còn giảm 90.000 đồng. Không chia lại khoản giảm đã mất cho V/W. Đánh giá lại quyền dùng ưu đãi, giá theo dòng, phân bổ giảm giá và tổng phải trả của giỏ mới, đồng thời kiểm tra điều kiện mua còn liên quan. Nêu rõ dòng nào bị bỏ và ưu đãi nào không còn áp dụng. Không gán các dòng còn lại thành sản phẩm bị cấm mua chỉ vì mất ưu đãi. Không âm thầm giữ giá cũ trái chính sách, tự thêm hàng để đạt ngưỡng hoặc tạo đơn với tổng mới mà chưa thực hiện bước xác nhận phù hợp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lý do chính không thể được chọn chỉ bằng dịch vụ nào trả lỗi trước?
2. “Chưa đánh giá” và “đã đánh giá nhưng chưa xác định” khác nhau như thế nào, và có được coi là đạt không?
3. Vì sao phải lọc quyền công bố trước khi xếp hạng và đếm số lý do?
4. Khi nào hai màn hình hiển thị hai câu khác nhau vẫn được xem là nhất quán?
5. Khách đã sửa đúng lỗi chính nhưng vẫn không mua được: điều này có chứng minh chính sách ưu tiên sai không?
6. Sản phẩm hiện ngừng bán có cho phép thay giá dòng đã chốt hoặc từ chối hoàn một phần đã đủ điều kiện không?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

**Câu 1.** Thứ tự phản hồi là biến động kỹ thuật, không biểu thị khả năng sửa hoặc quyền công bố. Với cùng quyết định và phiên bản chính sách, phải dùng quy tắc ưu tiên và phân xử đồng hạng cố định để kết quả không nhấp nháy theo mạng.

**Câu 2.** Chưa đánh giá nghĩa là kiểm tra chưa được thực hiện, có thể do phụ thuộc hoặc cổng bảo vệ; chưa xác định nghĩa là đã thử nhưng không có kết luận đáng tin, chẳng hạn dịch vụ lỗi. Cả hai không được tự chuyển thành đạt; kiểm tra bắt buộc còn thiếu phải ngăn kết luận mua thành công theo hợp đồng tương ứng.

**Câu 3.** Nếu xếp và đếm trước rồi chỉ ẩn nội dung ở giao diện, thứ tự, số lượng lỗi hoặc hành động vẫn có thể tiết lộ điều kiện nội bộ. Phản hồi công khai cần được tạo từ tập thông tin đã được phép, trong khi quyết định mua vẫn dùng đúng điều kiện cần thiết.

**Câu 4.** Khi ngữ cảnh, thời điểm hoặc mức dữ kiện khác nhau, như chưa có địa chỉ so với đã chọn một địa chỉ ngoài vùng. Cần truy được mã lý do, phiên bản và dữ kiện dẫn tới thay đổi; không được dùng câu cũ để phủ nhận quyết định mới.

**Câu 5.** Không nhất thiết. Một dòng có thể có nhiều chặn, và sửa lý do chính chỉ giải quyết một phần. Chính sách có vấn đề nếu đã hứa chắc chắn mua được hoặc che thông tin cần thiết; cách đúng là giải thích phạm vi và đánh giá lại toàn bộ điều kiện còn liên quan.

**Câu 6.** Không. Điều kiện nhận mua mới khác với cam kết đã chốt và nghĩa vụ sau mua. Phải xét quyền trả/hoàn theo giao dịch, chính sách áp dụng và phần số lượng liên quan; không dùng thông báo mở bán hiện tại để tự sửa khoản tiền lịch sử.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lý do ghi rõ dòng/biến thể/nhóm giao hoặc giỏ chịu tác động; một dòng lỗi không tự chặn mọi dòng độc lập.
- [ ] Các trạng thái không đạt, thiếu dữ kiện, chưa xác định và chưa đánh giá được phân biệt; ô trống không được hiểu là đạt.
- [ ] Quyết định quyền mua độc lập với thứ tự trình bày; mọi chặn bắt buộc còn hiệu lực vẫn được bảo vệ.
- [ ] Chính sách ưu tiên có phiên bản và quy tắc đồng hạng; hoán vị thứ tự phản hồi không đổi kết quả cuối cho cùng dữ kiện.
- [ ] Quyền công bố được áp dụng trước chọn/đếm lý do; phản hồi và hành động công khai không chứa chi tiết nội bộ bị hạn chế.
- [ ] Lý do chính đi kèm hành động hữu ích, không hứa sửa một điều kiện sẽ bảo đảm toàn bộ quyền mua.
- [ ] Đổi số lượng, địa chỉ, tài khoản hoặc bỏ dòng tạo ngữ cảnh cần đánh giá lại; thông báo cũ không thay thế kiểm tra mới.
- [ ] Mất ưu đãi được tách khỏi cấm mua; giá từng dòng và tổng mới được trình bày và xác nhận trước chốt đơn.
- [ ] Ca tranh chiếc cuối chỉ có tối đa lượng giữ được phép; bên thất bại nhận lý do theo kết quả mới.
- [ ] Gửi lại yêu cầu thành công không tạo đơn/giữ/thu trùng; đổi nội dung với mã cũ được nhận diện và xử lý rõ.
- [ ] Dòng đã mua có quyết định trả/hoàn riêng theo giá và ưu đãi đã chốt; ngừng bán mới không tự xóa quyền lợi sau mua.
- [ ] Bộ bằng chứng kiểm thử lưu đúng phiên bản giỏ, chính sách và kết quả, đồng thời không ghi dư dữ liệu cá nhân không cần thiết.

## Kết luận

Thứ tự giải thích là một phần của chính sách mua hàng: đúng phạm vi, đúng ngữ cảnh, đúng mức công bố và đủ ổn định để khách hiểu phải làm gì. Nó không thay thế việc đánh giá điều kiện, không tạo quyền giữ hàng, không cho phép tự đổi số lượng hay số tiền khách đã chọn.

Một đặc tả tốt giữ được ba điều cùng lúc: **quyết định mua đúng, giải thích không gây hiểu nhầm và hành động tiếp theo thực sự có ích**. Khi nhiều điều kiện cùng không đạt, hãy ưu tiên một lý do chính có cơ sở, giữ lại các chặn còn liên quan và kiểm tra lại sau mỗi thay đổi nghiệp vụ thay vì chỉ xóa thông báo trên màn hình.

## Tài liệu tham khảo

1. [W3C WAI — Understanding WCAG 2.2, SC 3.3.1: Error Identification](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html). Tra cách xác định đối tượng lỗi và diễn đạt lỗi bằng chữ; tài liệu không quy định một thứ tự nghiệp vụ mặc định cho mọi giỏ hàng.
2. [W3C WAI — Understanding WCAG 2.2, SC 3.3.3: Error Suggestion](https://www.w3.org/WAI/WCAG22/Understanding/error-suggestion.html). Tra nguyên tắc gợi ý sửa khi biết cách sửa, cùng giới hạn bảo mật; dùng để rà hành động đi kèm thông báo, không hứa vượt dữ kiện.
3. [Shopify — Cart and Checkout Validation Function API](https://shopify.dev/docs/api/functions/latest/cart-and-checkout-validation). Tra ví dụ kiểm tra điều kiện mua và gắn thông báo vào đúng phạm vi giỏ/trường trong checkout. Đây là cơ chế của Shopify, không phải nguồn quy định thứ tự P7 giả định của bài học.
4. [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests). Tra nhận diện yêu cầu gửi lại, so khớp tham số và phạm vi lưu kết quả của API tương ứng; hợp đồng chống trùng đơn hàng của cửa hàng cần được đặc tả riêng, không sao chép máy móc hành vi một API thanh toán.
