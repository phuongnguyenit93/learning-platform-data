# Đính chính bằng chứng mà không ghi đè lịch sử ban đầu

> **Trọng tâm bài học:** Thiết kế đính chính POD sao cho kết luận giao nhận và COD được sửa đúng phạm vi kiện, vận đơn và lần giao, trong khi vẫn truy được ghi nhận nguồn. **Nguyên tắc cốt lõi:** Giữ bản nguồn và nối thêm quyết định có thẩm quyền; chỉ dùng khẳng định đã được chấp nhận để tính kết quả hiện tại, không lấy lịch sử sai hoặc dữ liệu đến muộn làm căn cứ ghi nhận lại nghĩa vụ đã bị đính chính.

## Mục tiêu học tập

- Phân biệt bản ghi nguồn, khẳng định nghiệp vụ và kết luận hiện tại khi một POD bị đính chính.
- Xác định phạm vi ảnh hưởng đến kiện, vận đơn, lần giao và COD mà không suy rộng sang toàn bộ đơn hàng.
- Thiết kế dữ liệu trước/sau, căn cứ, phiên bản cơ sở và quyết định để truy vết một chuỗi đính chính.
- Xử lý gửi trùng, mất kết nối, cập nhật sai thứ tự và duyệt đồng thời mà không nhân đôi kết quả giao hoặc tiền.
- Viết quy tắc và tiêu chí nghiệm thu cho giao một phần, điều chỉnh COD đang chờ và bằng chứng phải hạn chế truy cập.

Một ảnh giao hàng bị gắn nhầm kiện, số tiền thu hộ nhập sai hoặc chữ ký gắn nhầm lần giao đều có thể khiến hệ thống kết luận sai rằng nghĩa vụ giao nhận đã hoàn tất. Sửa trực tiếp bản ghi cũ có vẻ nhanh, nhưng sẽ làm mất căn cứ để trả lời: ai đã ghi nhận điều gì, bộ phận nào đã dựa vào thông tin đó và vì sao kết luận hiện tại khác trước.

Trong nghiệp vụ logistics, đính chính bằng chứng giao nhận phải đồng thời đạt hai mục tiêu: **khôi phục cách hiểu đúng cho vận hành hiện tại** và **giữ được chuỗi quyết định trước đó**. Giữ lịch sử không có nghĩa tiếp tục dùng bằng chứng sai để tính hoàn tất giao hàng, trả COD hoặc xử lý khiếu nại.

Bài học này tập trung vào bằng chứng giao nhận của hàng hóa thông thường, được thu thập và truy cập đúng thẩm quyền. Các mã, số tiền, mốc giờ và quy tắc phê duyệt dưới đây là dữ liệu giả định để phân tích yêu cầu, không phải một chính sách áp dụng chung cho mọi doanh nghiệp.

## Từ lỗi nhập liệu đến sai kết luận giao nhận

Bằng chứng giao nhận, thường gọi là POD, có thể gồm xác nhận của người nhận, ảnh kiện tại điểm giao, kết quả quét mã, chữ ký điện tử hoặc chứng từ được phép sử dụng. Mỗi bằng chứng chỉ hỗ trợ một số khẳng định cụ thể. Ảnh một kiện không tự chứng minh hai kiện đã được giao; ảnh tại địa chỉ không tự chứng minh đã thu đủ tiền; kết quả quét mã không tự chứng minh người nhận đã chấp nhận hàng.

Cần tách ba lớp dữ liệu:

| Lớp | Ví dụ | Khi phát hiện sai |
|---|---|---|
| Ghi nhận nguồn | Ứng dụng gửi sự kiện `EV-301` kèm ảnh `ANH-301`, quét mã `SCAN-51`, số tiền người giao nhập | Giữ dấu vết bản ghi nguồn theo chính sách lưu trữ; không sửa thành một ghi nhận khác |
| Khẳng định nghiệp vụ | “Kiện `K-01` đã giao”, “lần giao `LG-01` đã thu 300.000 đồng” | Đính chính đúng khẳng định và đúng phạm vi bằng một bản ghi liên kết |
| Kết luận sử dụng hiện tại | Lần giao hợp lệ, vận đơn hoàn tất, số COD còn phải thu | Tính lại hoặc điều chỉnh có kiểm soát từ những khẳng định được chấp nhận |

Ví dụ, một ảnh thật nhưng gắn nhầm vận đơn là vấn đề **liên kết**, không phải lý do sửa ảnh để trông giống kiện của vận đơn đúng. Nếu chứng cứ chưa đủ xác định đã giao hay chưa, kết luận phù hợp là “chưa đủ căn cứ xác nhận”, không phải tự tạo thông tin thay thế.

Một đính chính được duyệt cũng không làm sự kiện ngoài đời xảy ra ngược lại. Nếu kiện thực tế đã giao, việc loại ảnh sai không tự biến kiện thành đang ở kho. Ngược lại, ảnh đúng được bổ sung cũng không chứng minh tiền đã vào quỹ nếu chưa có nghiệp vụ thu và bàn giao tiền tương ứng.

## Xác định đúng đối tượng cần đính chính

Không dùng một mã đơn duy nhất cho toàn bộ thao tác sửa bằng chứng. Trong bài toán giao nhiều kiện và giao nhiều lần, phạm vi sai thường nhỏ hơn phạm vi đơn hàng.

| Đối tượng | Vai trò trong giao nhận | Điều cần giữ khi đính chính |
|---|---|---|
| Đơn hàng | Nhu cầu mua/bán và các dòng hàng của khách | Không mặc định toàn bộ đơn đã giao chỉ vì một lần giao có POD |
| Kiện hàng | Đơn vị vật lý được quét, bàn giao và theo dõi | Xác định kiện nào thực sự có bằng chứng, số lượng nào được chấp nhận |
| Vận đơn | Hồ sơ vận chuyển theo quy ước của đơn vị logistics | Xác định tập kiện và nghĩa vụ vận chuyển mà kết luận hoàn tất đang áp dụng |
| Lần giao | Một lượt thực hiện giao trong một bối cảnh cụ thể | Giữ đúng người thực hiện, thời điểm, danh sách kiện và kết quả của lượt đó |
| Bằng chứng | Tài liệu hoặc ghi nhận hỗ trợ một khẳng định | Giữ nguồn gốc, liên kết ban đầu, trạng thái kiểm tra và các đính chính |
| Giao dịch COD | Nghiệp vụ tiền phải thu, đã thu, bàn giao hoặc hoàn tiền | Liên kết đến nghĩa vụ tiền và chứng từ liên quan, không suy ra chỉ từ POD |

Một vận đơn có thể có nhiều lần giao; một lần giao có thể chỉ giao được một phần số kiện. Quan hệ cụ thể giữa đơn hàng và vận đơn phụ thuộc thiết kế dịch vụ. Yêu cầu không nên mặc định chúng luôn là một-một.

Trước khi mở yêu cầu đính chính, người xử lý phải xác định được:

- Bản ghi bằng chứng nào bị nghi sai và khẳng định nào chịu ảnh hưởng.
- Kiện, vận đơn, lần giao nào liên quan; nếu liên quan dòng hàng thì nêu cả số lượng và đơn vị.
- Sai ở nội dung ghi nhận, liên kết đối tượng, phân loại bằng chứng hay kết luận sử dụng.
- Quyết định nào đã phát sinh: báo đã giao, đóng tuyến, tính phí, chi trả COD hoặc giải quyết khiếu nại.

Đính chính tại cấp đơn hàng mà không chỉ ra kiện và lần giao thường tạo tác động quá rộng. Ngược lại, chỉ thay ảnh mà không xử lý kết luận “đã giao đủ” sẽ để lại sai lệch vận hành.

## Mô hình lưu lịch sử: bản gốc, đính chính và góc nhìn hiện tại

### Bản gốc không phải là chân lý cuối cùng

Tại thời điểm tiếp nhận, hệ thống cấp một mã ổn định cho bằng chứng. Nội dung nguồn và các thuộc tính nguồn đã tiếp nhận không bị thay bằng giá trị khác khi người dùng bấm sửa. Bản ghi đính chính mới sẽ chỉ ra bản gốc, giá trị đang bị phản đối và nội dung được đề nghị thay thế hoặc rút khỏi sử dụng.

Cần phân biệt:

- **Bản nguồn:** hệ thống đã nhận gì ở thời điểm đó.
- **Chuỗi đính chính:** ai yêu cầu thay đổi cách sử dụng thông tin, lý do và quyết định xử lý.
- **Góc nhìn hiện tại:** thông tin nào đang được phép dùng để quyết định giao nhận.

Góc nhìn hiện tại có thể được cập nhật hoặc tính lại. Điều không được mất là khả năng giải thích nó được tạo từ bản nguồn và quyết định nào. Không cần tạo nhiều bản sao tệp ảnh chỉ để biểu diễn nhiều lần đính chính về liên kết.

### Dữ liệu nghiệp vụ tối thiểu

| Nhóm dữ liệu | Trường gợi ý | Ý nghĩa cần chốt |
|---|---|---|
| Định danh bằng chứng | `evidence_id`, `source_event_id`, `source_system` | Nhận diện ổn định bản nguồn và sự kiện gửi lên |
| Phạm vi ban đầu | `parcel_ids`, `waybill_id`, `delivery_attempt_id`, `claim_type` | Hệ thống đã gắn bằng chứng vào đâu, để chứng minh điều gì |
| Thời gian | `captured_at`, `received_at`, múi giờ hoặc độ lệch múi giờ | Phân biệt thời điểm được khai báo là thu thập và thời điểm máy chủ thực nhận |
| Tính toàn vẹn | Tham chiếu tệp được quản lý, dấu kiểm tra nội dung nếu có | Hỗ trợ nhận biết tệp thay đổi; không chứng minh nội dung là sự thật |
| Yêu cầu đính chính | `correction_id`, `target_evidence_id`, `target_claim_id`, `base_revision` | Chỉ rõ đang đề nghị sửa cách hiểu của bản nào, dựa trên phiên bản nào |
| Nội dung đề nghị | Loại lỗi, giá trị cũ, giá trị đề nghị, lý do, phạm vi ảnh hưởng | Cho phép người duyệt kiểm tra thay đổi chứ không chỉ đọc lời giải thích tự do |
| Căn cứ bổ sung | Tham chiếu nhật ký quét, bản kê, chứng từ hoặc bằng chứng được phép dùng | Cho thấy cơ sở của đề nghị; không đính kèm dữ liệu cá nhân không cần thiết |
| Quyết định | Người yêu cầu, người duyệt, thời điểm, kết quả, lý do quyết định | Phân biệt đề nghị với thông tin đã được chấp nhận |
| Liên kết điều chỉnh | Bản đính chính trước, bản bị thay thế, mã điều chỉnh COD nếu có | Truy vết lần sửa tiếp theo và tác động sang nghiệp vụ khác |

`claim_type` có thể phân biệt xác nhận nhận kiện, số lượng thực giao, danh tính vai trò người nhận hoặc số tiền khai báo thu. Một bằng chứng có thể hỗ trợ nhiều khẳng định; việc loại bỏ một khẳng định không nhất thiết vô hiệu toàn bộ bằng chứng cho mọi mục đích.

Không dùng một trường `updated_at` để thay thế cả thời gian sự kiện, thời gian yêu cầu và thời gian duyệt. Nếu ảnh chụp lúc 09:10 nhưng tải lên lúc 10:05 do mất mạng, hai mốc này phải cùng tồn tại. Thời điểm thu thập do thiết bị khai báo có thể chưa đáng tin cậy; khi có nghi vấn, lưu mức độ tin cậy hoặc kết quả xác minh thay vì tự sửa giờ để chuỗi thời gian trông hợp lý.

### Các kiểu đính chính thường gặp

| Kiểu | Cách xử lý có lịch sử | Không nên làm |
|---|---|---|
| Sai liên kết | Thêm quyết định loại liên kết sai và, khi có căn cứ, tạo liên kết đúng | Di chuyển bản gốc sang vận đơn khác khiến không còn thấy từng gắn nhầm |
| Sai số lượng giao | Thêm khẳng định số lượng được chấp nhận mới cho đúng kiện/dòng hàng | Đổi tổng số kiện trên lần giao mà không ghi rõ kiện nào |
| Sai số tiền khai báo | Giữ số khai báo nguồn, thêm kết quả xác minh và nghiệp vụ tiền liên quan | Sửa số COD cũ rồi coi như chưa từng có chênh lệch |
| Bằng chứng không đủ điều kiện | Đánh dấu không được dùng cho khẳng định cụ thể, bổ sung bằng chứng hợp lệ nếu có | Xóa tệp và để trạng thái hoàn tất không có căn cứ |
| Đính chính trước đó sai | Tạo đính chính mới, dẫn đến bản đã duyệt đang có hiệu lực | Sửa ngược nội dung của quyết định đã duyệt |

Nếu một liên kết cần được sửa từ `K-02` sang `K-01`, phải kiểm tra người yêu cầu có quyền xử lý cả hai phạm vi. Khi liên quan khách hàng khác, không cho phép tìm kiếm và mở rộng quyền xem dữ liệu chỉ để tự “tìm chỗ đúng” cho một ảnh. Hồ sơ chờ xác minh hoặc chuyển người có thẩm quyền là một kết quả hợp lệ.

## Quy trình đính chính gắn với vận hành giao nhận

### Từ phát hiện đến quyết định

Một quy trình khả dụng có thể gồm:

1. **Tiếp nhận nghi vấn.** Lưu người báo, nguồn phát hiện, bằng chứng đích và khẳng định bị nghi sai. Cấp mã yêu cầu để mọi bên trao đổi cùng một hồ sơ.
2. **Khoanh phạm vi ảnh hưởng.** Xác định kiện/lần giao bị ảnh hưởng và các tác vụ phụ thuộc. Nếu nghi vấn có căn cứ và đủ mức rủi ro theo chính sách, đặt kiểm soát tạm thời đúng phạm vi, chẳng hạn chặn chi trả khoản COD đang tranh chấp.
3. **Thu thập căn cứ được phép.** Đọc nhật ký quét mã, biên bản bàn giao, chứng từ COD hoặc bằng chứng bổ sung cần thiết. Không coi một lời giải thích tự do là căn cứ duy nhất khi thay đổi quyền lợi hoặc tiền.
4. **Lập nội dung đề nghị.** Nêu rõ “từ gì sang gì”, phần nào vẫn giữ nguyên, hiệu lực đề nghị và cách xử lý tác động đã phát sinh.
5. **Kiểm tra và phê duyệt.** Xác nhận quyền, tính đầy đủ, phiên bản cơ sở, xung đột và quy tắc nghiệp vụ. Kết quả có thể là duyệt, từ chối hoặc yêu cầu bổ sung.
6. **Áp dụng có kiểm soát.** Ghi quyết định mới, cập nhật góc nhìn hiện tại, tạo các đầu việc hoặc thông điệp điều chỉnh cho hệ thống liên quan. Không báo toàn bộ tác động đã hoàn thành nếu còn bước đang chờ.
7. **Đối chiếu và đóng yêu cầu.** Kiểm tra các kết luận và số tiền sau điều chỉnh; lưu bước nào đã xong, bước nào còn vướng, ai chịu trách nhiệm.

Không bắt mọi đính chính dùng cùng một luồng phê duyệt. Sửa nhãn phân loại không làm đổi kết quả giao có thể khác với thay người nhận, giảm số kiện đã giao hoặc đổi số tiền đã thu. Tuy vậy, cơ chế nhanh vẫn phải ghi người thực hiện, lý do, bản trước và bản sau. Với trường hợp ảnh hưởng tiền hoặc tranh chấp, quy tắc phân tách người đề nghị và người duyệt cần được xác định rõ theo chính sách doanh nghiệp.

### Trạng thái của yêu cầu không phải trạng thái của kiện

Một máy trạng thái đơn giản cho **yêu cầu đính chính**:

```mermaid
flowchart TD
    A["Tiếp nhận đề nghị có mã"] --> B["Xác minh phạm vi và căn cứ"]
    B --> C{"Căn cứ đủ và đúng quyền?"}
    C -->|Chưa đủ| D["Cần bổ sung, giữ lịch sử"]
    D --> B
    C -->|Đủ| E["Chờ duyệt trên phiên bản hiện hành"]
    E -->|Không chấp nhận| F["Từ chối, lưu lý do"]
    E -->|Cơ sở đã đổi| B
    E -->|Chấp nhận| G["Ghi quyết định đã duyệt"]
    G --> H["Áp dụng kết luận và tác động liên quan"]
    H -->|Còn lỗi| I["Ghi phần đang chờ và thử lại có kiểm soát"]
    I --> H
    H -->|Đối chiếu đủ| J["Đã áp dụng đủ phạm vi, đóng hồ sơ"]
```

Việc rút một đề nghị hoặc đóng hồ sơ bị từ chối vẫn phải để lại dấu vết. Một yêu cầu đã áp dụng không quay về nháp để sửa nội dung; nếu sai, mở yêu cầu mới có liên kết.

Các trạng thái khác phải được theo dõi riêng:

- Bằng chứng: được tiếp nhận, đang bị nghi vấn, được chấp nhận cho khẳng định nào, bị loại khỏi khẳng định nào.
- Kiện/lần giao: kết quả giao theo quy tắc vận hành, kèm tình trạng xác minh nếu cần.
- Tác động phụ thuộc: đã điều chỉnh trạng thái, đang chờ điều chỉnh COD, đang chờ đối soát hoặc đã hoàn thành.

“Yêu cầu đã duyệt” chưa đồng nghĩa “COD đã điều chỉnh” hoặc “khiếu nại đã đóng”. Cách hiển thị không được gộp những kết quả này thành một nhãn “đã sửa”.

### Thông tin người xử lý cần thấy

Màn hình xử lý nên đặt cạnh nhau: khẳng định đang có hiệu lực, nội dung nguồn, đề nghị thay đổi, căn cứ và tác động dự kiến. Với ảnh hoặc chứng từ, chỉ mở nội dung khi vai trò và mục đích cho phép; người duyệt liên kết có thể chỉ cần mã kiện, kết quả kiểm tra và bản xem đã che thông tin.

Góc nhìn cho vận hành phải ưu tiên **kết luận hiện tại và việc cần làm**. Lịch sử được mở khi cần đối chiếu, có nhãn “bản nguồn”, “đã bị thay thế” hoặc “đang tranh chấp”. Không để người dùng lấy nhầm ảnh cũ làm bản hiện hành chỉ vì ảnh nằm đầu danh sách.

## Quy tắc khi quét trùng, mất mạng và cập nhật sai thứ tự

Đính chính không chỉ là nút sửa trên giao diện. Ứng dụng giao hàng có thể gửi lại dữ liệu; người duyệt và điều phối có thể thao tác đồng thời; một sự kiện cũ có thể đến sau quyết định mới.

| Tình huống | Quy tắc cần mô tả trong yêu cầu |
|---|---|
| Cùng sự kiện nguồn được gửi lại | Cùng định danh và cùng nội dung không tạo thêm một bằng chứng nghiệp vụ, một lần giao hoặc một khoản thu. Có thể lưu lần tiếp nhận lại trong nhật ký kỹ thuật |
| Cùng định danh nhưng nội dung khác | Báo xung đột để kiểm tra, không coi đó là bản cập nhật hợp lệ của bản gốc |
| Hai sự kiện quét khác mã nhưng cùng kiện | Không tự cộng thành hai kiện. Kiểm tra bối cảnh lượt quét, loại thao tác và lần giao; có thể là quét hợp lệ ở hai công đoạn |
| Cùng yêu cầu duyệt được gửi lại | Chỉ có một quyết định và một lần áp dụng tác động nghiệp vụ tương ứng |
| Hai người đính chính cùng một khẳng định | So sánh phiên bản cơ sở. Khi bản hiện hành đã đổi, người duyệt sau phải đọc lại và quyết định, không ghi đè âm thầm |
| Ảnh nguồn đến sau yêu cầu đính chính | Lưu cả hai; nếu chưa có đối tượng đích, giữ yêu cầu chờ liên kết/xác minh. Không tự duyệt chỉ vì tệp vừa xuất hiện |
| Sự kiện “giao đủ” cũ đồng bộ sau đính chính “giao một phần” | Sự kiện cũ vẫn là lịch sử tiếp nhận nhưng không tự thay kết luận đã được duyệt mới |
| Một lần giao mới có kết quả khác | Đánh giá trong lần giao mới; không dùng kết quả mới để sửa lịch sử lần trước |

Không chọn bản hiện hành chỉ bằng `received_at` lớn nhất. Đó là thứ tự hệ thống nhận dữ liệu, không phải thứ tự các quyết định có thẩm quyền. Cũng không chỉ dựa vào thời gian do điện thoại gửi lên, vì đồng hồ có thể lệch. Quan hệ đến bản cơ sở, số phiên bản quyết định và trạng thái phê duyệt mới xác định chuỗi áp dụng.

Ví dụ, yêu cầu `DC-02` được tạo dựa trên phiên bản 1. Trước khi duyệt, `DC-01` đã làm bản hiện hành thành phiên bản 2. Hệ thống phải yêu cầu đánh giá lại `DC-02` trên phiên bản 2. Nếu hai thay đổi thực sự độc lập, chính sách có thể cho phép kết hợp sau khi kiểm tra; không mặc định mọi yêu cầu đến sau đều thắng.

Khi lưu quyết định và cập nhật kết luận ở các hệ thống khác nhau, cần một cách chuyển tiếp có thể thử lại mà không nhân đôi tác động. Về nghiệp vụ, phải quan sát được ít nhất ba kết quả: quyết định đã lưu, tác động nào đã áp dụng, tác động nào chờ thử lại. Nếu sổ COD chưa nhận được điều chỉnh thì không ghi “đã đối soát xong”.

## Sản phẩm mẫu: sửa giao đủ thành giao một phần

### Dữ kiện ban đầu

Giả sử chính sách dịch vụ cho phép giao từng kiện và thu COD tương ứng từng kiện. Giá trị nghĩa vụ COD đã được phân bổ rõ: `K-01` là 300.000 đồng, `K-02` là 200.000 đồng; không suy ra phân bổ bằng cách chia đều. Hai kiện thuộc vận đơn `VD-08`, phục vụ đơn hàng `DH-08`. Lần giao thứ nhất là `LG-01`.

| Mốc tiếp nhận trên hệ thống | Ghi nhận |
|---|---|
| 09:20 | Nhận sự kiện `EV-301` của `LG-01`: ứng dụng khai báo đã giao `K-01`, `K-02`, thu 500.000 đồng; ảnh `ANH-301` được gắn làm POD cho cả hai kiện |
| 09:21 | Theo dữ liệu lúc đó, hệ thống phát sinh kết luận “đã giao đủ” cho vận đơn và ghi nhận COD khai báo 500.000 đồng |
| 10:00 | Kiểm soát viên phát hiện ảnh chỉ thể hiện `K-01`; mở nghi vấn. Riêng ảnh không đủ để kết luận `K-02` ở đâu |
| 10:15 | Nhật ký quét `SCAN-52` ghi nhận `K-02` tại bàn tiếp nhận hàng quay về; biên bản bàn giao tương ứng xác nhận kiện này chưa giao được trong `LG-01` |
| 10:25 | Đối chiếu hồ sơ giao `K-01` và bảng kê bàn giao tiền của `LG-01`: số thực thu, thực bàn giao được xác minh là 300.000 đồng; nguồn 500.000 đồng là khai báo sai |
| 10:40 | Yêu cầu `DC-301` được duyệt: chỉ `K-01` được xác nhận giao trong `LG-01`; `K-02` chưa giao được; số COD xác minh của lượt này là 300.000 đồng |

Trong ví dụ này, doanh nghiệp có đủ căn cứ được phép sử dụng để xác minh kết quả. Nếu chỉ có ảnh không rõ số kiện mà thiếu nhật ký và biên bản, không được tự kết luận kiện còn lại đã quay về. “Không đủ bằng chứng giao” và “đã nhận lại kiện tại điểm khai thác” là hai khẳng định khác nhau.

### Cách ghi nhận sau đính chính

`EV-301` vẫn cho thấy ứng dụng đã gửi lời khai gì lúc 09:20. `DC-301` liên kết đến các khẳng định bị sửa của `EV-301`, lưu giá trị trước/sau, căn cứ, người đề nghị và người duyệt. Bản hiện hành sau áp dụng thể hiện:

| Phạm vi | Kết luận được dùng hiện tại | Lịch sử vẫn phải truy được |
|---|---|---|
| `K-01` trong `LG-01` | Đã giao, có bằng chứng được chấp nhận | Ban đầu ảnh từng được dùng cho cả hai kiện |
| `K-02` trong `LG-01` | Chưa giao được; ghi nhận quay về theo chứng từ riêng | Đã từng bị khai báo nhầm là đã giao |
| `LG-01` | Giao một phần: 1/2 kiện | Kết luận giao đủ ban đầu và quyết định đính chính |
| `VD-08` | Chưa hoàn tất toàn bộ nghĩa vụ giao | Thời điểm từng phát sinh kết luận hoàn tất không đúng |
| COD của `LG-01` | Đã xác minh thực thu 300.000 đồng | Khai báo nguồn 500.000 đồng và căn cứ chênh 200.000 đồng |
| COD còn phải thu | 200.000 đồng cho `K-02`, theo chính sách giả định | Không biến khoản chưa thu thành khoản người giao làm thiếu |

Trong tình huống này, 200.000 đồng là **khoản chưa thu từ người nhận**, không phải tự động là khoản thất thoát của người giao. Nếu chứng từ cho thấy đã thu 500.000 đồng nhưng chỉ bàn giao 300.000 đồng thì đó là một tình huống chênh quỹ khác, cần quy trình xử lý tiền riêng. Hai tình huống không được nhập làm một chỉ vì cùng lệch 200.000 đồng.

Nếu sổ tiền đã ghi nhận 500.000 đồng thành một giao dịch có hiệu lực, nghiệp vụ cần bút toán điều chỉnh hoặc đảo và ghi lại theo chính sách sổ, liên kết `DC-301`, thay vì cập nhật số tiền của giao dịch gốc. Nếu số 500.000 đồng mới chỉ là khai báo chờ xác minh, lưu kết quả đối chiếu và chuyển đúng trạng thái; không tự tạo bút toán đã thu hoặc hoàn tiền khi chưa có nghiệp vụ tương ứng.

Nếu khoản COD đã được chi trả dựa trên thông tin sai, sửa POD không thu hồi được tiền. Hồ sơ phải tạo tác vụ điều chỉnh tài chính có chủ sở hữu và trạng thái riêng. Việc chi trả, thu hồi hoặc bù trừ phải tuân theo thẩm quyền và quy trình đã thống nhất.

### Dữ liệu đến muộn không được mở lại kết luận cũ

Lúc 11:00, thiết bị có mạng trở lại và gửi lại `EV-301`. Hệ thống nhận diện sự kiện đã có, không tạo thêm lần giao, không đưa `K-02` về đã giao và không cộng thêm 500.000 đồng.

Nếu thiết bị gửi một sự kiện khác có nội dung “giao đủ” nhưng thời điểm thu thập khai báo là 09:05, hệ thống vẫn lưu nguồn đến muộn. Tuy nhiên, sự kiện đó không được tự vượt qua quyết định `DC-301`. Nếu nó chứa căn cứ mới có giá trị, người có thẩm quyền mở đánh giá tiếp theo; nếu không, bản hiện hành vẫn giữ kết quả đã duyệt.

Ngày sau, `K-02` có thể được giao thành công trong `LG-02` và thu 200.000 đồng. Vận đơn lúc đó mới đủ điều kiện hoàn tất theo chính sách ví dụ. `LG-01` vẫn là lần giao một phần, không bị viết lại thành giao đủ nhờ kết quả của `LG-02`.

### Bộ quy tắc đầu ra và lý do thiết kế

Trong sản phẩm mẫu này, quy ước khẳng định ban đầu là phiên bản 1; quyết định được chấp nhận của `DC-301` tạo phiên bản 2. Đây là phiên bản khẳng định nghiệp vụ, không phải số lần ứng dụng tải ảnh. Hồ sơ đầu ra nối các dữ kiện đã nêu như sau:

| Thành phần đầu ra | Nội dung hoàn chỉnh của mẫu |
|---|---|
| Nguồn được bảo toàn | `EV-301`, `ANH-301`, phạm vi gắn ban đầu `LG-01` / `K-01`, `K-02`; lời khai giao đủ, thu 500.000 đồng không bị sửa ngược |
| Quyết định liên kết | `DC-301` nhắm các khẳng định giao và COD của `EV-301`, dựa trên phiên bản 1, được duyệt lúc 10:40 thành phiên bản 2; hồ sơ phải có định danh vai trò đề nghị và người duyệt được phân quyền |
| Căn cứ cho từng thay đổi | Hồ sơ giao được chấp nhận của `K-01`; `SCAN-52` cùng biên bản quay về cho `K-02`; bảng kê bàn giao tiền và kết quả xác minh cho số thực thu 300.000 đồng |
| Kết quả giao hiện tại | `K-01` đã giao, `K-02` chưa giao được trong `LG-01`; `LG-01` giao một phần, `VD-08` chưa hoàn tất; không cập nhật toàn bộ `DH-08` nếu còn nghĩa vụ khác |
| Kết quả tiền hiện tại | Thực thu đã xác minh 300.000 đồng; nghĩa vụ chưa thu 200.000 đồng thuộc `K-02`; tác động vào sổ có mã liên kết riêng và chỉ ghi hoàn tất khi có xác nhận áp dụng |
| Điều kiện đóng hồ sơ | Mọi tác động thuộc phạm vi quyết định đã được đối chiếu hoặc đã tách thành đầu việc được bàn giao rõ theo chính sách; không dùng nhãn đóng hồ sơ để che một điều chỉnh tiền còn chờ |

Ba điểm phân tích thiết kế cần bảo vệ:

1. **Tách khẳng định giao khỏi khẳng định thu tiền:** cùng một nguồn có thể sai cả hai, nhưng căn cứ và cách khắc phục khác nhau. Vì vậy, bảng kê tiền xác minh 300.000 đồng không được dùng thay biên bản quay về để xác định vị trí `K-02`.
2. **Nối quyết định vào phiên bản cơ sở:** giúp giải thích vì sao kết luận hiện tại khác lời khai nguồn và chặn yêu cầu duyệt đồng thời ghi đè nhau. Đến muộn hay gửi lại không tạo quyền thay thế phiên bản 2.
3. **Tách áp dụng giao nhận khỏi áp dụng COD:** vận hành có thể đã biết phải giao tiếp `K-02` trong khi sổ tiền chưa xác nhận điều chỉnh. Theo dõi riêng giúp điều phối tiếp tục đúng việc mà đối soát không báo xong sớm.

Bộ tiêu chí nghiệm thu dạng Given–When–Then cho đầu ra này:

| Mã | Given: Điều kiện đầu | When: Hành động | Then: Kết quả phải kiểm chứng |
|---|---|---|---|
| AC-01 | `EV-301` ở phiên bản 1 và hồ sơ xác minh đầy đủ như mẫu | Người có thẩm quyền duyệt `DC-301` trên đúng phiên bản | Tạo phiên bản 2 với kết quả từng kiện và COD nêu trên; bản nguồn cùng giá trị trước/sau vẫn truy được theo quyền |
| AC-02 | Phiên bản 2 đã có hiệu lực | Thiết bị gửi lại đúng `EV-301` sau mất mạng | Không thêm kiện đã giao, không cộng tiền, không khôi phục kết luận giao đủ; lưu được lần tiếp nhận lại khi cần đối chiếu |
| AC-03 | Quyết định giao nhận đã áp dụng, thông điệp điều chỉnh sổ tiền chưa được xác nhận | Người xử lý xem hoặc thử lại tác động tiền | Hiển thị COD đang chờ đối chiếu; dùng cùng mã tác động để không tạo khoản điều chỉnh thứ hai |
| AC-04 | Chỉ có ảnh `K-01`, chưa có căn cứ quay về hay bảng kê tiền | Người xử lý đề nghị dùng mẫu kết luận đầy đủ | Không tự xác nhận `K-02` quay về, thực thu 300.000 đồng hay thiếu quỹ 200.000 đồng; chuyển xác minh phần còn thiếu |

AC-04 là nhánh ngoại lệ của mẫu, không cộng dồn với nhánh đã xác minh đầy đủ. Các ảnh, nhật ký và bảng kê thiếu phải được thu thập hợp pháp hoặc ghi nhận chưa có, tuyệt đối không dựng bằng chứng để đủ hồ sơ.

## Kiểm soát lịch sử nhưng không lưu tràn lan dữ liệu cá nhân

“Không ghi đè lịch sử” là yêu cầu về truy vết nghiệp vụ, không phải lý do lưu mọi ảnh, địa chỉ hoặc chữ ký vô thời hạn và mở cho mọi nhân viên.

Các yêu cầu cần đi cùng nhau:

- Chỉ thu thập bằng chứng được phép và cần cho mục đích giao nhận. Không yêu cầu ảnh giấy tờ tùy thân, khuôn mặt hay không gian riêng chỉ vì biểu mẫu có ô tải ảnh.
- Phân quyền xem bản nguồn, bản đã che thông tin và lịch sử phê duyệt theo nhiệm vụ. Một bộ phận chỉ cần trạng thái giao không mặc nhiên cần ảnh chữ ký.
- Khi cần che thông tin để sử dụng nội bộ, tạo bản dẫn xuất có nhãn và liên kết đến nguồn, nếu nguồn được phép giữ. Không thay tệp nguồn bằng ảnh đã sửa rồi gọi đó là bản chụp ban đầu.
- Ghi nhận người truy cập hoặc xuất dữ liệu nhạy cảm theo chính sách kiểm soát. Bản xuất cũng phải có phạm vi quyền phù hợp, không đưa liên kết công khai của tệp nguồn vào báo cáo.
- Khi có nghĩa vụ hạn chế xử lý, xóa hoặc hết hạn lưu trữ, thực hiện qua quy trình được phép. Chỉ giữ siêu dữ liệu kiểm toán tối thiểu trong phạm vi được phép; không phục hồi hoặc giữ bản sao ẩn để né yêu cầu xóa.

Ví dụ, một ảnh gắn nhầm có thông tin người nhận của vận đơn khác. Người xử lý có thể lập yêu cầu hạn chế truy cập ngay theo quy trình và ghi lý do không sử dụng ảnh cho vận đơn hiện tại. Nếu ảnh phải bị xóa theo chính sách, lịch sử có thể thể hiện “nội dung không còn khả dụng theo quyết định xử lý dữ liệu”, mã quyết định và ảnh hưởng đến kết luận, thay vì tiếp tục cho xem ảnh.

Dấu kiểm tra nội dung giúp phát hiện tệp thay đổi nhưng không xác nhận ảnh chụp đúng người, đúng địa điểm hoặc đúng thời điểm. Nhật ký được ghi nối tiếp cũng chưa tự bảo đảm không thể can thiệp. Cần phân quyền, kiểm soát sửa/xóa và giám sát phù hợp; tránh cam kết “bất biến tuyệt đối” nếu thiết kế thực tế không đáp ứng.

## Chuyển thành yêu cầu nghiệp vụ có thể nghiệm thu

Khi mô tả tính năng, cần viết được cả kết quả hiện tại lẫn dấu vết phải bảo toàn. “Cho phép sửa POD và có log” quá mơ hồ: chưa biết log ghi gì, ai được sửa, trạng thái nào thay đổi và số tiền nào được phép tác động.

Một yêu cầu rõ hơn có thể là:

> Khi yêu cầu đính chính số kiện đã giao được duyệt, hệ thống phải tạo quyết định mới liên kết với bằng chứng và phiên bản khẳng định đang có hiệu lực; không sửa nội dung nguồn. Kết luận giao của từng kiện trong lần giao bị ảnh hưởng được tính lại theo chính sách. Các tác động COD được xử lý riêng và có trạng thái theo dõi. Người có quyền phải truy được giá trị trước/sau, căn cứ và người quyết định.

Bộ tình huống nghiệm thu dưới đây kiểm tra riêng từng rủi ro:

| Tình huống thử | Kết quả phải quan sát được |
|---|---|
| Đính chính ảnh gắn sai kiện được duyệt | Liên kết sai không còn dùng để xác nhận giao; liên kết ban đầu và quyết định vẫn truy được theo quyền |
| Đề nghị thiếu căn cứ hoặc bị từ chối | Không thay bản hiện hành chỉ vì người dùng đã gửi yêu cầu; hồ sơ và lý do từ chối vẫn có lịch sử |
| Đính chính “2 kiện đã giao” thành “1 kiện đã giao” | Chỉ kiện có căn cứ được xác nhận; vận đơn không còn hoàn tất nếu nghĩa vụ còn lại chưa đạt; không tự xác định vị trí kiện kia |
| Cùng sự kiện được gửi ba lần | Một ghi nhận nghiệp vụ nguồn, không tăng số kiện hay tiền; việc gửi lại không khôi phục nội dung đã bị đính chính |
| Cùng định danh gửi nội dung khác | Có cảnh báo/xử lý xung đột, không thay nguồn im lặng |
| Sự kiện cũ đến sau quyết định mới | Lịch sử tiếp nhận đầy đủ; kết luận có hiệu lực không bị đảo chỉ vì nhận sau |
| Hai yêu cầu duyệt trên cùng phiên bản | Yêu cầu sau gặp kiểm tra phiên bản và phải đánh giá lại nếu bản cơ sở đã thay đổi |
| Đã lưu quyết định nhưng cập nhật sổ COD lỗi | Hiển thị phần giao nhận đã áp dụng và phần COD đang chờ; thử lại không ghi tiền hai lần |
| Đính chính một lần giao rồi giao tiếp lần sau | Lịch sử lần giao đầu giữ kết quả đúng sau đính chính; lần sau có mã riêng và chỉ hoàn tất khi đủ điều kiện |
| Người không có quyền mở nguồn nhạy cảm | Không xem hoặc tải được nội dung; vẫn nhận thông tin nghiệp vụ tối thiểu theo vai trò |
| Phát hiện quyết định đã áp dụng còn sai | Tạo yêu cầu đính chính tiếp theo có liên kết; quyết định cũ không bị sửa ngược |

Các con số phải nghiệm thu theo đơn vị. Với tình huống `VD-08`, sau `DC-301` có 1 kiện đã giao trong `LG-01`, 300.000 đồng thực thu đã xác minh và 200.000 đồng còn phải thu theo giả định. Sau khi `LG-02` giao `K-02` và thu đúng phần còn lại, tổng thực thu được xác minh là 500.000 đồng, không phải 800.000 hay 1.000.000 đồng do cộng cả khai báo sai và bản gửi lại.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Sửa trực tiếp số COD 500.000 thành 300.000 đồng trong nguồn | Nhầm kết quả xác minh với lời khai ban đầu; mất căn cứ lý giải chênh lệch và trách nhiệm đối soát | Giữ 500.000 đồng trong nguồn, nối quyết định xác minh 300.000 đồng; nếu sổ đã có hiệu lực, tạo điều chỉnh được phép và liên kết mã quyết định |
| Loại ảnh sai rồi cho cả đơn hàng về trạng thái chưa giao | Dùng phạm vi đơn thay kiện/lần giao; có thể phủ nhận phần giao hợp lệ hoặc làm mất dấu vị trí hàng | Đánh dấu khẳng định nào không còn căn cứ; tính lại từng kiện trong lần giao, tổng hợp vận đơn theo quy tắc; không tự suy ra hàng đã về kho |
| Lấy bản có `received_at` mới nhất làm kết luận đúng | Nhầm thời gian tiếp nhận với hiệu lực quyết định; bản cũ gửi lại sau mất mạng có thể phục hồi giao đủ sai | Kiểm tra liên kết bản cơ sở và phiên bản quyết định; dữ liệu đến muộn được lưu nguồn, chỉ đổi kết luận qua đánh giá được phép |
| Xem hai lần quét hoặc hai lần gửi là hai kiện / hai khoản tiền | Không phân biệt sự kiện truyền lại và thao tác vận hành độc lập; tăng sai số kiện hoặc COD | Cùng định danh, cùng nội dung thì nhận diện gửi lại; khác nội dung thì báo xung đột; khác mã quét vẫn kiểm tra cùng kiện và công đoạn trước khi tổng hợp |
| Báo “đã sửa xong” ngay khi duyệt nhưng tác động COD còn lỗi | Gộp phê duyệt, áp dụng và đối soát; bộ phận tiền có thể chi trả theo số chưa điều chỉnh | Hiển thị từng tác động và phần đang chờ; chỉ xác nhận sổ đã cập nhật sau đối chiếu, thử lại cùng mã tác động để tránh ghi tiền hai lần |
| Giữ bản sao ảnh nhạy cảm bí mật hoặc mở toàn bộ lịch sử cho mọi người | Hiểu sai “giữ lịch sử” thành quyền lưu và xem vô hạn; vượt phạm vi xử lý dữ liệu được phép | Hạn chế/xóa theo quyết định được phép; chỉ giữ siêu dữ liệu kiểm toán cần thiết trong phạm vi cho phép, phân quyền bản nguồn và bản che thông tin riêng |

## Bài thực hành

Các bài dưới đây độc lập, tăng dần từ xác định phạm vi đến thiết kế tổng hợp. Không chuyển kết luận hay số tiền của bài này sang bài khác.

### Bài 1: Tách nguồn và kết luận hiện tại

`VD-21` phục vụ `DH-21`, gồm `K-21A`, `K-21B`, không thu COD. Nguồn `EV-21` của `LG-21` khai báo giao đủ hai kiện. Hồ sơ xác minh được chấp nhận chỉ xác nhận `K-21A` đã giao; với `K-21B` chưa đủ căn cứ kết luận đã giao hoặc ở đâu. Chính sách chỉ hoàn tất vận đơn khi mọi kiện được giao hợp lệ. Người có thẩm quyền đã duyệt đính chính `DC-21` theo hồ sơ này.

**Đầu ra:** Lập bảng năm dòng cho nguồn, quyết định, `K-21A`, `K-21B` và `VD-21`: nội dung phải giữ, kết luận được dùng và điều còn chưa biết. Nêu vì sao không được cho toàn bộ `DH-21` thành giao thất bại.

### Bài 2: Duyệt đồng thời trên bản cơ sở cũ

Xét riêng `VD-08`: `DC-301` và `DC-302` đều được lập trên phiên bản 1 của khẳng định liên quan `EV-301`. `DC-301` điều chỉnh giao đủ thành giao một phần và vừa được áp dụng thành phiên bản 2. `DC-302` đề nghị đổi liên kết ảnh của `K-01`, chưa duyệt; chưa biết việc đổi ảnh có ảnh hưởng khẳng định giao của `K-01` hay không.

**Đầu ra:** Viết ba kiểm tra trước khi duyệt `DC-302`, cùng cách xử lý nếu thay đổi độc lập và nếu xung đột. Nêu bản nào phải được giữ trong lịch sử; không mặc định đổi ảnh là thay đổi vô hại.

### Bài 3: Gửi lại, sự kiện đến muộn và tác động tiền chưa rõ kết quả

`VD-33` gồm `K-33A` COD 120.000 đồng, `K-33B` COD 80.000 đồng; cho phép giao và thu từng kiện theo phân bổ này. Nguồn `EV-33` khai giao đủ, thu 200.000 đồng trong `LG-33`; sổ đã ghi giao dịch 200.000 đồng. Sau xác minh đầy đủ, `DC-33` phiên bản 2 được duyệt: chỉ `K-33A` đã giao, thực thu 120.000 đồng, `K-33B` chưa giao và chưa thu. Tác động giao nhận đã áp dụng. Chính sách cho phép điều chỉnh sổ giảm 80.000 đồng liên kết `DC-33` bằng mã `ADJ-33`; đã gửi nhưng chưa nhận xác nhận kết quả.

Sau đó có bản gửi lại đúng `EV-33`, sự kiện khác `EV-34` khai giao đủ với giờ thiết bị trước quyết định và không có căn cứ mới, rồi yêu cầu gửi lại `ADJ-33`.

**Đầu ra:** Lập bảng xử lý ba đầu vào mới; nêu tổng số sự kiện nguồn khác mã được giữ, kết quả giao/COD xác minh, đích số dư sổ và điều chưa thể khẳng định về sổ. Không cộng số khai báo nguồn thành tiền thực thu.

### Bài 4: Hạn chế ảnh nhưng không xóa dấu vết quyết định

Ảnh `ANH-48` đang gắn với `VD-48` chứa thông tin người nhận của vận đơn khác. Quyết định xử lý dữ liệu `P-48` của người có thẩm quyền yêu cầu hạn chế xem ngay và xóa nội dung ảnh theo quy trình. Quyết định này cho phép giữ mã bằng chứng, mã vận đơn liên quan, lý do loại khỏi sử dụng và liên kết quyết định, nhưng không cho giữ bản sao ảnh hay thông tin người nhận trong nhật ký. Vận đơn từng bị đánh dấu giao đủ dựa riêng trên ảnh này; chưa có căn cứ thay thế.

**Đầu ra:** Nêu dữ liệu được giữ, dữ liệu không được giữ, kết luận nghiệp vụ cần rà soát và hai phép thử quyền xem/xuất báo cáo. Không tự coi quyết định xóa ảnh là chứng minh hàng chưa giao hoặc đã về kho.

### Bài 5: Thiết kế khi thiếu căn cứ giao và tiền

Xét nhánh độc lập của `VD-08`: `EV-301` khai giao `K-01`, `K-02` và thu 500.000 đồng trong `LG-01`. Mới có `ANH-301` thể hiện `K-01`, chưa có hồ sơ xác nhận người nhận chấp nhận hàng, `SCAN-52`, biên bản quay về hay bảng kê tiền. Nghĩa vụ COD phân bổ `K-01` là 300.000 đồng, `K-02` là 200.000 đồng, nhưng chưa xác minh số đã thu. Chính sách cho phép đặt kiểm soát tạm thời khoản chi trả có tranh chấp, có người chịu trách nhiệm xác minh; không cho tạo giao dịch tiền từ suy đoán.

**Đầu ra:** Lập bảng quyết định cho bốn khẳng định: `K-01` đã giao, `K-02` đã giao, `K-02` đã quay về và đã thu đủ COD. Mỗi dòng nêu biết gì, chưa biết gì, căn cứ cần bổ sung. Viết ba tiêu chí Given–When–Then kiểm tra việc gửi nghi vấn chưa làm thành kết luận cuối, tạm kiểm soát đúng khoản và không tạo bằng chứng/giao dịch giả.

## Câu hỏi tự kiểm tra

1. Vì sao bản nguồn và kết luận hiện tại có thể khác nhau mà không làm mất tính truy vết?
2. Một ảnh giao hàng đúng kiện có tự chứng minh đã thu đủ COD không? Vì sao?
3. Dấu kiểm tra nội dung của tệp ảnh giúp kiểm tra điều gì, và không chứng minh điều gì?
4. Điều gì xảy ra nếu hệ thống luôn chọn sự kiện có thời gian tiếp nhận mới nhất sau một lần mất mạng?
5. Tại sao “đã duyệt đính chính” không đồng nghĩa “đã điều chỉnh COD xong”?
6. Khi kiện còn lại được giao thành công trong lần giao mới, có nên sửa lần giao trước thành giao đủ không?

## Đáp án gợi ý

<details>
<summary>Đáp án bài thực hành 1–5</summary>

### Bài 1

| Phạm vi | Cách ghi nhận phù hợp |
|---|---|
| Nguồn `EV-21` | Giữ lời khai ban đầu là giao hai kiện cùng liên kết nguồn; không sửa số lượng gốc |
| Quyết định `DC-21` | Lưu phạm vi, trước/sau, căn cứ, vai trò đề nghị/duyệt và phiên bản; đây là lý do kết luận hiện tại khác nguồn |
| `K-21A` trong `LG-21` | Đã giao theo hồ sơ được chấp nhận; không bị hủy theo phần sai của kiện còn lại |
| `K-21B` trong `LG-21` | Chưa đủ căn cứ xác nhận giao; vị trí thực tế còn chưa rõ, không tự ghi đã quay về |
| `VD-21` | Chưa đủ điều kiện hoàn tất vì chưa xác nhận giao mọi kiện; cần xác minh phần còn lại |

Không đổi cả `DH-21` thành thất bại: đã có phần giao hợp lệ, còn phạm vi đơn hàng có thể bao gồm nghĩa vụ khác ngoài vận đơn này. Trạng thái tổng hợp phải dựa quy tắc và phạm vi thật, không lấy nghi vấn một kiện phủ nhận mọi phần đã thực hiện.

### Bài 2

Ba kiểm tra: (1) đối chiếu `base_revision=1` với phiên bản hiện hành 2 và yêu cầu đánh giá lại; (2) so sánh khẳng định/kiện mà việc đổi ảnh tác động, bao gồm tính hợp lệ của căn cứ giao `K-01`; (3) kiểm tra quyền trên phạm vi liên kết cũ/mới, căn cứ và tác động dự kiến đến giao/COD. Nếu độc lập sau kiểm tra, cập nhật cơ sở đề nghị và duyệt theo chính sách trên bản hiện hành. Nếu xung đột hoặc làm mất căn cứ, yêu cầu bổ sung hay từ chối, không ghi đè phiên bản 2. Giữ nguồn, `DC-301`, đề nghị ban đầu và diễn biến đánh giá của `DC-302`; vì cả quyết định cũ và lý do xem xét lại đều cần giải thích được.

### Bài 3

| Đầu vào mới | Xử lý |
|---|---|
| Bản gửi lại `EV-33` | Nhận diện cùng mã, cùng nội dung; không thêm một bằng chứng nghiệp vụ, lần giao hay khoản thu |
| `EV-34` đến muộn | Giữ sự kiện nguồn riêng và thời gian tiếp nhận; không tự thay phiên bản 2 vì không có quyết định có thẩm quyền mới |
| Gửi lại `ADJ-33` | Tra cứu/đối chiếu kết quả và thử lại cùng mã tác động, không cấp mã mới gây giảm tiền lần hai |

Có hai sự kiện nguồn khác mã được giữ: `EV-33` và `EV-34`. Kết luận hiện tại vẫn chỉ `K-33A` đã giao, thực thu xác minh 120.000 đồng, còn phải thu 80.000 đồng cho `K-33B`. Đích số dư sổ sau điều chỉnh là 200.000 − 80.000 = 120.000 đồng. Chưa nhận xác nhận không chứng minh điều chỉnh thất bại hay thành công: không khẳng định số dư sổ hiện tại đã là 120.000 đồng, cũng không gửi thêm một điều chỉnh độc lập. Giữ trạng thái chờ đối chiếu cho đến khi quan sát được kết quả để tránh nhân đôi tác động khi phản hồi bị mất.

### Bài 4

Giữ đúng phần `P-48` cho phép: mã bằng chứng, mã vận đơn liên quan, lý do không dùng, liên kết quyết định và dấu vết xử lý được phép. Không giữ tệp ảnh, bản sao ẩn hoặc chép lại thông tin người nhận vào nhật ký. Hạn chế xem ngay và xóa qua quy trình được phép; lịch sử có nhãn nội dung không còn khả dụng và dẫn `P-48`. Rà soát khẳng định giao đủ: do căn cứ duy nhất bị loại, phải chuyển phần chưa đủ căn cứ sang xác minh theo chính sách, không tự kết luận hàng chưa giao hoặc đã quay về.

Phép thử thứ nhất: người vận hành chỉ có quyền xem trạng thái không mở hay tải được nguồn bị hạn chế. Phép thử thứ hai: báo cáo lịch sử của người được phép chỉ chứa siêu dữ liệu được giữ và liên kết quyết định, không có ảnh hay đường dẫn công khai khôi phục nội dung đã xóa. Hai thử nghiệm ngăn việc xuất báo cáo trở thành đường vượt hạn chế xem.

### Bài 5

| Khẳng định | Biết gì / chưa biết gì | Căn cứ cần bổ sung |
|---|---|---|
| `K-01` đã giao | Có ảnh thể hiện kiện, chưa có xác nhận chấp nhận hàng; ảnh đơn lẻ chưa đủ kết luận giao hợp lệ theo dữ kiện này | Hồ sơ xác nhận nhận hàng được chấp nhận cho đúng kiện/lần giao, kết quả xác minh phù hợp |
| `K-02` đã giao | Có lời khai nguồn nhưng ảnh không hỗ trợ; chưa xác minh kết quả thực tế | Bằng chứng giao đúng `K-02` và đúng lần giao, hoặc kết quả xác minh có thẩm quyền |
| `K-02` đã quay về | Không có căn cứ vị trí; thiếu bằng chứng giao không đồng nghĩa đã quay về | Nhật ký tiếp nhận và biên bản bàn giao quay về được đối chiếu |
| Đã thu đủ COD | Có nghĩa vụ 500.000 đồng và lời khai, chưa có số thực thu xác minh | Chứng từ thu/bàn giao tiền, bảng kê và kết quả đối soát theo quy trình |

Ba tiêu chí mẫu:

1. **Given** chỉ có dữ kiện thiếu như đề, **When** gửi nghi vấn đính chính, **Then** lưu nguồn và hồ sơ chờ xác minh; không tự duyệt các khẳng định giao, vị trí hoặc số thực thu chỉ từ ảnh. Vì gửi yêu cầu không phải quyết định chấp nhận một sự thật mới.
2. **Given** chính sách cho phép kiểm soát khoản chi trả tranh chấp của `VD-08`, **When** người có quyền đặt kiểm soát, **Then** ghi rõ đúng khoản/phạm vi, lý do, chủ sở hữu xác minh và điều kiện gỡ; không chặn mọi khoản không liên quan. Vì kiểm soát rủi ro phải tương xứng phạm vi chưa rõ.
3. **Given** chưa có bảng kê và chưa xác minh giao, **When** người dùng muốn đóng hồ sơ bằng số 300.000 đồng hoặc ảnh thay thế không có nguồn hợp lệ, **Then** không chấp nhận kết luận/bằng chứng đó và không tạo thu, hoàn hay thiếu quỹ tự động; yêu cầu căn cứ hợp lệ. Vì nghĩa vụ phân bổ không chứng minh số đã thu và thiếu dữ liệu không cho phép dựng bằng chứng.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–6</summary>

1. **Bản nguồn cho biết đã nhận gì, kết luận hiện tại cho biết được phép dùng gì.** Quyết định liên kết có giá trị trước/sau, căn cứ, người duyệt và phiên bản giải thích sự khác biệt; sửa nguồn trực tiếp mới làm mất mối giải thích đó.
2. **Không.** Ảnh có thể hỗ trợ khẳng định giao trong phạm vi nhất định; tiền cần nghiệp vụ thu, chứng từ và đối soát riêng. Kiện đã giao không có nghĩa tiền đã vào quỹ.
3. **Dấu kiểm tra hỗ trợ phát hiện nội dung tệp có thay đổi so với giá trị đã ghi.** Nó không chứng minh ảnh đúng người, đúng kiện, đúng thời điểm hay việc giao đã thực sự diễn ra; nguồn gốc và căn cứ nghiệp vụ vẫn phải kiểm tra.
4. **Nguồn cũ gửi lại có thể vô tình khôi phục kết luận sai.** Thời gian nhận chỉ phản ánh đồng bộ; cần quan hệ phiên bản và quyết định được chấp nhận để chọn bản có hiệu lực, đồng thời vẫn lưu nguồn đến muộn.
5. **Duyệt là chấp nhận nội dung, áp dụng COD còn phụ thuộc tác động vào sổ và đối chiếu.** Khi thông điệp lỗi hoặc chưa rõ kết quả, phải giữ phần đang chờ và kiểm tra trước khi báo hoàn tất để tránh thiếu hoặc ghi tiền hai lần.
6. **Không.** Lần giao mới có mã, bằng chứng và kết quả riêng; nó có thể hoàn tất nghĩa vụ còn lại của vận đơn nhưng không thay sự thật lần trước đã giao một phần. Giữ tách giúp đối chiếu trách nhiệm và tiền của từng lần.

</details>

## Checklist nghiệm thu

- [ ] Truy được từ kết luận hiện tại đến đúng nguồn, khẳng định, kiện, vận đơn và lần giao bị đính chính.
- [ ] Bản nguồn và liên kết ban đầu không bị ghi đè; quyết định có trước/sau, lý do, căn cứ, người yêu cầu và người duyệt.
- [ ] Yêu cầu chưa duyệt hoặc bị từ chối không tự đổi khẳng định được chấp nhận; trạng thái chờ xác minh hiển thị rõ.
- [ ] Kiểm tra phiên bản cơ sở ngăn hai quyết định xung đột ghi đè nhau; bản đính chính tiếp theo giữ liên kết quyết định trước.
- [ ] Giao một phần chỉ xác nhận đúng kiện và số lượng có căn cứ; không tự suy ra vị trí kiện còn lại hay kết quả toàn đơn.
- [ ] Cùng mã nguồn/cùng nội dung gửi lại không tăng số kiện, lần giao hay tiền; cùng mã/khác nội dung được báo xung đột.
- [ ] Sự kiện cũ đến muộn không đảo kết luận đã duyệt; lưu riêng thời gian thu thập và tiếp nhận cùng mức tin cậy cần thiết.
- [ ] COD khai báo, thực thu xác minh, bàn giao, nghĩa vụ chưa thu và chênh quỹ được phân biệt; phép tính dùng đúng phân bổ và đơn vị đồng.
- [ ] Nếu sổ đã ghi tiền, có nghiệp vụ điều chỉnh được phép, mã liên kết ổn định và kiểm tra thử lại không nhân đôi tác động.
- [ ] Giao nhận đã áp dụng nhưng COD chưa xác nhận vẫn hiện phần đang chờ, có người xử lý; không báo đối soát hoàn tất sớm.
- [ ] Quyền xem/xuất nguồn và lịch sử được thử theo vai trò; hạn chế hoặc xóa đúng quy trình, không giữ bản sao ẩn để né quyết định.
- [ ] Lần giao tiếp theo có mã riêng; hoàn tất vận đơn sau đó không viết lại kết quả lần giao trước hoặc dựng POD để lấp dữ kiện thiếu.

## Ghi nhớ

Điểm kiểm tra cuối cùng của thiết kế là khả năng trả lời cùng lúc hai câu hỏi: **“Hiện tại được phép tin và làm gì?”** và **“Vì sao trước đây hệ thống đã ghi nhận khác?”** Đính chính tốt không xóa câu trả lời cũ, không để câu trả lời cũ tiếp tục gây tác động sai, và không tạo thêm bằng chứng để lấp chỗ trống của dữ kiện.

## Tài liệu tham khảo

- [GS1: EPCIS](https://www.gs1.org/standards/epcis): Tra cứu chuẩn sự kiện truy xuất logistics, định danh sự kiện và cơ chế khai báo sự kiện có lỗi, liên hệ sự kiện đính chính; hữu ích khi xác định lịch sử quét và phạm vi thay thế khẳng định.
- [W3C: PROV-DM: The PROV Data Model](https://www.w3.org/TR/prov-dm/): Tra cứu mô hình nguồn gốc dữ liệu, quan hệ dẫn xuất, phiên bản và trách nhiệm để thiết kế liên kết giữa bản nguồn, đính chính và góc nhìn hiện tại.
- [NIST CSRC: SP 800-92, Guide to Computer Security Log Management](https://csrc.nist.gov/): Tìm tài liệu SP 800-92 trong kho ấn phẩm chính thức để tra cứu quản lý nhật ký, bảo vệ và sử dụng log khi điều tra; bổ trợ yêu cầu truy vết, không thay bằng chứng giao hoặc chứng từ tiền.

Các nguồn trên hỗ trợ mô hình và kiểm soát dữ liệu; quy tắc giao một phần, phân bổ COD, thẩm quyền duyệt và thời hạn giữ/xóa bằng chứng phải được chốt theo dịch vụ và chính sách áp dụng của doanh nghiệp. Các mã và quyết định trong bài là ví dụ giả định, không phải bằng chứng giao hàng thật.
