# Phân biệt mô hình kiểm thử với bản sao chi tiết của mã triển khai

Mô hình kiểm thử mô tả cách một hệ thống được kỳ vọng phản ứng với đầu vào, sự kiện và trạng thái. Mô hình giúp người kiểm thử suy ra những tình huống cần kiểm tra, xác định kết quả mong đợi và nhận ra các đường hành vi quan trọng. Một mô hình hữu ích giữ lại những quy tắc có ý nghĩa đối với người dùng hoặc nghiệp vụ, đồng thời lược bỏ những chi tiết triển khai không ảnh hưởng đến hành vi cần xác minh.

Một bản sao chi tiết của mã triển khai lại mô tả hệ thống theo cấu trúc chương trình: lớp, hàm, biến, câu lệnh điều kiện, vòng lặp và thứ tự gọi hàm. Cách mô tả này có thể hữu ích khi lập kế hoạch kiểm thử cấu trúc, nhưng nếu dùng nó làm chuẩn độc lập cho hành vi nghiệp vụ thì dễ lặp lại chính giả định hoặc lỗi trong mã nguồn.

Điểm quan trọng là phân biệt **mô hình điều gì hệ thống phải làm** với **mô tả hệ thống đang được lập trình như thế nào**. Hai góc nhìn có thể bổ sung cho nhau, nhưng cần được đặt đúng mục tiêu. Bài học này trình bày cách xây dựng mô hình hành vi ở mức phù hợp, chuyển mô hình thành test case và tránh biến mô hình thành một bản chép lại của mã.

Sau bài học, người học có thể:

- Giải thích mục đích và mức trừu tượng của một mô hình kiểm thử hành vi.
- Nhận biết mô hình dựa trên yêu cầu khác với bản sao cấu trúc mã triển khai.
- Xác định trạng thái, sự kiện, điều kiện, hành động và kết quả quan sát được.
- Dùng mô hình trạng thái và các dạng mô hình khác để suy ra test case hợp lệ, biên và không hợp lệ.
- Đánh giá mô hình về tính đầy đủ, nhất quán, khả năng truy vết và nguy cơ phụ thuộc vào lỗi triển khai.

## 1. Mô hình kiểm thử là gì?

Mô hình kiểm thử là một biểu diễn có chủ đích của một phần hệ thống nhằm trả lời những câu hỏi kiểm thử cụ thể. Tùy mục tiêu, mô hình có thể mô tả:

- Quan hệ giữa đầu vào và đầu ra.
- Các trạng thái có thể có và sự kiện làm thay đổi trạng thái.
- Điều kiện nghiệp vụ và hành động tương ứng.
- Trình tự tương tác giữa người dùng, hệ thống và dịch vụ bên ngoài.
- Ràng buộc dữ liệu, giới hạn và bất biến cần luôn đúng.

Mô hình không cần tái hiện toàn bộ sản phẩm. Nó chỉ giữ những yếu tố cần thiết để suy ra hành vi có thể kiểm chứng. Ví dụ, khi kiểm thử quy trình đặt chỗ, người kiểm thử có thể cần biết chỗ đang trống, được giữ tạm, đã xác nhận hay đã hết hạn. Họ không nhất thiết phải mô hình hóa tên bảng cơ sở dữ liệu, lớp xử lý thanh toán hoặc cách hệ thống lưu bộ đếm thời gian.

Một mô hình tốt giúp trả lời ba câu hỏi:

1. **Điều kiện nào đang có?** Ví dụ: chỗ còn trống, thời gian giữ chỗ chưa hết, thanh toán đã thành công.
2. **Sự kiện nào xảy ra?** Ví dụ: người dùng giữ chỗ, thanh toán, hủy hoặc thời hạn giữ chỗ kết thúc.
3. **Kết quả nào phải quan sát được?** Ví dụ: chỗ được xác nhận, được giải phóng, hoặc yêu cầu bị từ chối với trạng thái phù hợp.

Mô hình thường được biểu diễn bằng bảng, sơ đồ trạng thái, bảng quyết định, sơ đồ hoạt động, sơ đồ tương tác hoặc một tập quy tắc có cấu trúc. Hình thức không quyết định chất lượng. Điều quan trọng là mô hình phải rõ nghĩa, nhất quán và đủ cụ thể để tạo ra test case có kết quả mong đợi.

## 2. Mô hình hành vi và bản sao mã triển khai khác nhau thế nào?

| Tiêu chí | Mô hình hành vi phục vụ kiểm thử | Bản sao chi tiết của mã triển khai |
|---|---|---|
| Câu hỏi chính | Hệ thống phải phản ứng thế nào trong tình huống này? | Chương trình hiện thực hành vi bằng cấu trúc nào? |
| Cơ sở thường dùng | Yêu cầu, quy tắc nghiệp vụ, hợp đồng, tiêu chí chấp nhận, chính sách | Mã nguồn, lớp, hàm, biến, nhánh, vòng lặp và lời gọi hàm |
| Mức trừu tượng | Giữ trạng thái, điều kiện và kết quả có ý nghĩa với hành vi | Giữ nhiều chi tiết kỹ thuật và thứ tự xử lý nội bộ |
| Cách tạo test | Chọn đầu vào, sự kiện và trạng thái để kiểm tra quy tắc | Chọn dữ liệu để chạy câu lệnh, nhánh, điều kiện hoặc đường đi |
| Độ ổn định khi tái cấu trúc | Thường ổn định nếu quy tắc bên ngoài không đổi | Có thể phải thay đổi khi lớp, hàm hoặc cấu trúc mã thay đổi |
| Nguy cơ chính | Bỏ sót quy tắc hoặc đơn giản hóa sai hành vi | Sao chép cùng giả định và cùng lỗi với chương trình |
| Bằng chứng hướng tới | Hành vi quan sát được có đáp ứng yêu cầu không? | Cấu trúc mã cần kiểm tra đã được thực thi chưa? |

Ví dụ, quy tắc “thanh toán thành công trước khi thời hạn giữ chỗ kết thúc thì xác nhận chỗ” có thể được mô hình hóa thành chuyển tiếp `HELD -> CONFIRMED` với điều kiện `now < holdUntil`. Mô hình không cần biết điều kiện này được đặt trong hàm `PaymentService.confirm()`, một bộ xử lý sự kiện hay một câu truy vấn cơ sở dữ liệu.

Ngược lại, bản sao mã có thể ghi lại nguyên văn hàm xử lý, tên biến `holdUntil`, từng nhánh `if` và thứ tự gọi các hàm. Nếu mã đang dùng dấu `>` sai thay vì `>=`, một bản sao trung thành có thể lặp lại sai sót đó và khiến test bỏ qua trường hợp đúng tại thời điểm hết hạn.

### 2.1. Mô hình không phải bản thiết kế chi tiết của toàn hệ thống

Mô hình có thể đơn giản hơn nhiều so với hệ thống thật. Chẳng hạn, một quy trình đặt chỗ có thể được biểu diễn bằng năm trạng thái nghiệp vụ. Hệ thống triển khai có thể có hàng chục lớp, nhiều bảng dữ liệu, hàng đợi sự kiện và dịch vụ thanh toán. Những chi tiết đó chỉ cần xuất hiện trong mô hình nếu chúng ảnh hưởng trực tiếp đến câu hỏi kiểm thử đang xét.

Đơn giản hóa không có nghĩa là bỏ qua quy tắc quan trọng. Mô hình phải giữ các khác biệt làm thay đổi kết quả. Nếu hai trạng thái nội bộ dẫn đến hành vi quan sát được khác nhau, không nên gộp chúng chỉ để sơ đồ trông gọn hơn. Ngược lại, nếu hai trạng thái nội bộ luôn có cùng hành vi trong phạm vi kiểm thử, có thể gộp chúng ở mức trừu tượng phù hợp.

### 2.2. Mô hình hành vi vẫn có thể được dùng cùng kiểm thử hộp trắng

Mô hình hành vi thường được xây dựng từ yêu cầu và dùng để xác minh hành vi bên ngoài. Tuy nhiên, mô hình không bị giới hạn ở kiểm thử hộp đen. Nhóm có thể dùng mô hình để chọn các đường đi nghiệp vụ, sau đó xem mã để bảo đảm các nhánh tương ứng đã được thực thi. Cũng có thể xây dựng một mô hình cấu trúc riêng cho mục tiêu bao phủ nhánh hoặc luồng dữ liệu.

Điều cần tránh là nhầm lẫn hai loại bằng chứng. Mô hình hành vi trả lời liệu hệ thống có thực hiện đúng quy tắc không; mô hình cấu trúc trả lời những phần mã nào đã được thực thi. Bao phủ cấu trúc cao không thay thế việc kiểm chứng kết quả nghiệp vụ.

## 3. Xây dựng mô hình hành vi từ quy tắc nghiệp vụ

Xét ví dụ minh họa về đặt chỗ một chỗ ngồi cho một phiên dịch vụ. Các quy tắc giả định được xác định rõ như sau:

1. Chỉ chỗ đang trống mới có thể được giữ tạm.
2. Giữ chỗ thành công tạo thời hạn giữ chỗ là 5 phút kể từ thời điểm hệ thống chấp nhận yêu cầu.
3. Nếu thanh toán thành công trước thời hạn giữ chỗ, chỗ chuyển sang trạng thái đã xác nhận.
4. Nếu thời điểm hiện tại bằng hoặc lớn hơn thời hạn giữ chỗ mà chưa thanh toán thành công, chỗ hết hạn giữ và trở lại trạng thái trống.
5. Thanh toán đến tại hoặc sau thời hạn giữ chỗ không được xác nhận chỗ.
6. Chỗ đã xác nhận có thể được hủy trước thời điểm bắt đầu phiên dịch vụ; khi hủy thành công, chỗ được giải phóng.
7. Chỗ đã hủy hoặc hết hạn không thể được xác nhận bằng một thao tác thanh toán đến muộn. Người dùng phải tạo yêu cầu giữ chỗ mới.
8. Với hai yêu cầu giữ cùng một chỗ đến đồng thời, nhiều nhất một yêu cầu được chấp nhận.

Đây là quy tắc của ví dụ để minh họa cách mô hình hóa. Trong dự án thật, chính sách về hoàn tiền, phí hủy, thời điểm bắt đầu dịch vụ, xử lý thanh toán trễ và tranh chấp giữa các yêu cầu phải được xác nhận từ chủ sở hữu nghiệp vụ.

### 3.1. Xác định ranh giới và đối tượng cần mô hình hóa

Trước tiên, xác định phần hành vi nào nằm trong phạm vi. Ở ví dụ này, đối tượng được mô hình hóa là trạng thái của một chỗ ngồi trong một phiên dịch vụ. Người dùng, cổng thanh toán và hệ thống thông báo là các tác nhân hoặc nguồn sự kiện tương tác với đối tượng.

Phân biệt đối tượng nghiệp vụ với thành phần kỹ thuật giúp tránh đưa chi tiết không cần thiết vào mô hình. “Chỗ ngồi” và “yêu cầu giữ chỗ” là khái niệm nghiệp vụ. `ReservationEntity`, `PaymentHandler` hay `RedisLock` có thể là thành phần triển khai, nhưng không nhất thiết là trạng thái hoặc tác nhân trong mô hình hành vi.

### 3.2. Xác định trạng thái

Trạng thái biểu thị điều kiện hiện tại có ý nghĩa đối với các hành động tiếp theo. Với ví dụ đặt chỗ, có thể dùng các trạng thái:

| Trạng thái | Ý nghĩa nghiệp vụ | Hành vi chính được phép |
|---|---|---|
| `AVAILABLE` | Chỗ đang trống | Có thể yêu cầu giữ chỗ |
| `HELD` | Chỗ được giữ tạm trong một khoảng thời gian | Có thể thanh toán trước hạn; có thể hết hạn |
| `CONFIRMED` | Chỗ đã được xác nhận | Có thể sử dụng hoặc hủy theo chính sách |
| `CANCELLED` | Chỗ đã được hủy thành công | Không thể xác nhận lại bằng yêu cầu cũ |
| `EXPIRED` | Thời hạn giữ chỗ đã kết thúc mà chưa thanh toán thành công | Không thể xác nhận bằng yêu cầu cũ |

Các trạng thái `CANCELLED` và `EXPIRED` có thể được xem là trạng thái kết thúc của một yêu cầu giữ chỗ. Chỗ ngồi được giải phóng và có thể tạo một yêu cầu giữ chỗ mới; điều đó không có nghĩa yêu cầu cũ quay ngược về `AVAILABLE`.

### 3.3. Xác định sự kiện, điều kiện và kết quả

Một chuyển tiếp nên ghi rõ trạng thái trước, sự kiện, điều kiện áp dụng và trạng thái sau. Bảng dưới đây là mô hình hành vi ở mức nghiệp vụ:

| Trạng thái hiện tại | Sự kiện | Điều kiện | Trạng thái kế tiếp | Kết quả quan sát được |
|---|---|---|---|---|
| `AVAILABLE` | Yêu cầu giữ chỗ | Chỗ vẫn trống tại thời điểm xử lý | `HELD` | Trả kết quả giữ chỗ thành công và thời hạn 5 phút |
| `AVAILABLE` | Yêu cầu giữ chỗ | Chỗ đã được một yêu cầu khác giữ hoặc xác nhận | `AVAILABLE` | Từ chối yêu cầu; không tạo giữ chỗ thứ hai |
| `HELD` | Thanh toán thành công | `now < holdUntil` | `CONFIRMED` | Trả kết quả xác nhận chỗ |
| `HELD` | Hết thời hạn hoặc kiểm tra tại `now >= holdUntil` | Chưa có thanh toán thành công hợp lệ | `EXPIRED` | Giữ chỗ cũ hết hiệu lực; giải phóng chỗ |
| `HELD` | Thanh toán thành công đến muộn | `now >= holdUntil` | `EXPIRED` | Không xác nhận; yêu cầu cũ hết hiệu lực |
| `CONFIRMED` | Yêu cầu hủy | Trước thời điểm bắt đầu phiên | `CANCELLED` | Xác nhận hủy và giải phóng chỗ |
| `CONFIRMED` | Yêu cầu hủy | Đã đến hoặc qua thời điểm bắt đầu phiên | `CONFIRMED` | Từ chối hủy theo quy tắc của ví dụ |
| `CANCELLED` hoặc `EXPIRED` | Thanh toán của yêu cầu cũ | Bất kỳ | Không đổi | Từ chối xác nhận từ yêu cầu cũ |

Sơ đồ rút gọn:

```mermaid
stateDiagram-v2
    [*] --> AVAILABLE
    AVAILABLE --> HELD: Yêu cầu giữ chỗ được chấp nhận
    HELD --> CONFIRMED: Thanh toán thành công trước hạn
    HELD --> EXPIRED: now >= holdUntil
    CONFIRMED --> CANCELLED: Hủy trước giờ bắt đầu
    CANCELLED --> [*]
    EXPIRED --> [*]
```

Sơ đồ biểu diễn vòng đời của một yêu cầu giữ chỗ; `CANCELLED` và `EXPIRED` là trạng thái kết thúc. Khi một trong hai trạng thái này được ghi nhận, chỗ ngồi được giải phóng để một yêu cầu mới có thể bắt đầu vòng đời riêng từ `AVAILABLE`. Nếu cần mô tả đồng thời cả hai khía cạnh, hãy tách mô hình thành hai đối tượng: trạng thái yêu cầu giữ chỗ và trạng thái khả dụng của chỗ. Việc tách này tránh nhập nhằng giữa “yêu cầu đã hết hạn” với “chỗ hiện đang trống”.

### 3.4. Xác định bất biến

Bất biến là điều kiện phải luôn đúng trong mọi trạng thái hợp lệ. Chúng giúp phát hiện lỗi không chỉ ở từng chuyển tiếp mà còn ở sự nhất quán của toàn mô hình.

Với ví dụ đặt chỗ, các bất biến có thể gồm:

- Một chỗ ngồi chỉ có tối đa một yêu cầu giữ chỗ còn hiệu lực tại một thời điểm.
- Một yêu cầu chỉ có thể ở một trạng thái tại một thời điểm.
- Yêu cầu ở trạng thái `CONFIRMED` phải có một kết quả thanh toán thành công hợp lệ.
- Yêu cầu `EXPIRED` không thể được xác nhận bằng sự kiện thanh toán đến muộn.
- Yêu cầu `CANCELLED` không thể quay lại `CONFIRMED` bằng cùng mã yêu cầu.
- Thời hạn giữ chỗ được tạo từ thời điểm chấp nhận giữ chỗ và có khoảng thời gian đúng theo quy tắc.

Bất biến thường là nguồn tốt để thiết kế test theo rủi ro. Ví dụ, kiểm tra hai yêu cầu giữ chỗ đồng thời giúp xác minh bất biến “tối đa một yêu cầu giữ chỗ còn hiệu lực”. Một test chỉ kiểm tra phản hồi của một yêu cầu riêng lẻ có thể không phát hiện lỗi tranh chấp.

## 4. Từ mô hình đến test case

Mô hình có giá trị khi tạo ra các trường hợp kiểm thử cụ thể. Người kiểm thử cần chọn tiêu chí bao phủ phù hợp, sau đó ghi rõ trạng thái ban đầu, sự kiện, dữ liệu, thời điểm và kết quả mong đợi.

### 4.1. Bao phủ trạng thái và chuyển tiếp

Các tiêu chí thường dùng gồm:

- **Bao phủ trạng thái:** mỗi trạng thái trong phạm vi được đi tới ít nhất một lần.
- **Bao phủ chuyển tiếp:** mỗi chuyển tiếp hợp lệ được thực thi ít nhất một lần.
- **Bao phủ cặp chuyển tiếp:** kiểm tra các cặp chuyển tiếp liên tiếp để phát hiện lỗi phụ thuộc thứ tự sự kiện.
- **Bao phủ chuyển tiếp không hợp lệ:** thử sự kiện không được phép ở một trạng thái và xác minh hệ thống từ chối an toàn.
- **Bao phủ điều kiện biên:** kiểm tra ngay trước, đúng tại và ngay sau mốc thời gian hoặc giới hạn.

Bao phủ trạng thái không đảm bảo bao phủ chuyển tiếp. Chẳng hạn, test có thể đưa hệ thống tới `HELD` và `CONFIRMED`, nhưng chưa kiểm tra chuyển tiếp từ `HELD` sang `EXPIRED`. Cũng không nên chỉ chạy các chuyển tiếp hợp lệ: việc xác minh một yêu cầu thanh toán cũ không thể xác nhận lại chỗ đã hết hạn là một phần quan trọng của hành vi.

### 4.2. Test case suy ra từ mô hình

| ID | Trạng thái ban đầu | Sự kiện và dữ liệu | Kết quả mong đợi | Phần mô hình được kiểm tra |
|---|---|---|---|---|
| TC-RES-001 | `AVAILABLE` | Người dùng yêu cầu giữ chỗ; chỗ chưa có yêu cầu hiệu lực | Chuyển sang `HELD`; trả thời hạn 5 phút | Chuyển tiếp `AVAILABLE -> HELD` |
| TC-RES-002 | `HELD` | Thanh toán thành công tại `holdUntil - 1 giây` | Chuyển sang `CONFIRMED` | Thanh toán trước hạn |
| TC-RES-003 | `HELD` | Thanh toán thành công tại đúng `holdUntil` | Yêu cầu cũ hết hạn; không xác nhận chỗ | Biên `now = holdUntil` |
| TC-RES-004 | `HELD` | Thanh toán thành công tại `holdUntil + 1 giây` | Không xác nhận chỗ; yêu cầu cũ ở trạng thái hết hạn | Thanh toán sau hạn |
| TC-RES-005 | `CONFIRMED` | Yêu cầu hủy trước giờ bắt đầu phiên | Chuyển sang `CANCELLED`; giải phóng chỗ | Hủy hợp lệ |
| TC-RES-006 | `CONFIRMED` | Yêu cầu hủy tại hoặc sau giờ bắt đầu phiên | Giữ nguyên `CONFIRMED`; trả kết quả từ chối | Điều kiện biên của chính sách hủy |
| TC-RES-007 | `EXPIRED` | Gửi lại thanh toán của yêu cầu cũ | Không xác nhận; không làm mất hiệu lực của trạng thái hết hạn | Chuyển tiếp không hợp lệ |
| TC-RES-008 | `AVAILABLE` | Hai người dùng gửi yêu cầu giữ cùng một chỗ gần như đồng thời | Tối đa một yêu cầu được chấp nhận; không có hai giữ chỗ hiệu lực | Bất biến về tính duy nhất |

Với TC-RES-008, cần quan sát kết quả cuối cùng và dữ liệu giữ chỗ có hiệu lực, không chỉ kiểm tra mã phản hồi của từng yêu cầu. Nếu hệ thống xử lý bất đồng bộ, cần xác định cách chờ trạng thái ổn định và nguồn dữ liệu đáng tin cậy để xác minh.

Các mốc thời gian trong test phải dùng cùng quy ước đồng hồ với hệ thống. Nếu thời gian được lưu đến mili giây, có thể dùng `T - 1 ms`, `T` và `T + 1 ms`. Nếu độ chính xác là giây, dùng giây. Nên điều khiển thời gian bằng clock giả hoặc cơ chế cố định thời gian trong môi trường test để tránh kết quả chập chờn.

### 4.3. Kết hợp mô hình trạng thái với bảng quyết định

Mô hình trạng thái mô tả hành trình của đối tượng qua thời gian. Bảng quyết định bổ sung các tổ hợp điều kiện chi phối một hành động. Ví dụ, khi xử lý thanh toán, kết quả phụ thuộc vào trạng thái giữ chỗ và thời điểm thanh toán:

| Trạng thái giữ chỗ | Thanh toán thành công? | Thời điểm so với `holdUntil` | Hành động mong đợi |
|---|---|---|---|
| `HELD` | Có | Trước hạn | Xác nhận chỗ |
| `HELD` | Có | Đúng hạn hoặc sau hạn | Hết hạn; từ chối xác nhận |
| `HELD` | Không | Trước hạn | Tiếp tục giữ đến khi có sự kiện khác hoặc hết hạn |
| `EXPIRED` | Có | Đến muộn | Từ chối xác nhận từ yêu cầu cũ |
| `CONFIRMED` | Có, thông báo lặp | Bất kỳ | Giữ kết quả xác nhận đã có; cách xử lý lặp cần theo hợp đồng thanh toán |

Dòng cuối gợi ra một câu hỏi cần xác nhận trong yêu cầu: hệ thống có nhận thông báo thanh toán lặp hay không và phải xử lý idempotency thế nào? Không nên tự đặt hành vi chỉ từ mô hình hiện tại. Ghi câu hỏi đó thành giả định hoặc điểm cần làm rõ, rồi cập nhật mô hình khi có quyết định nghiệp vụ hoặc hợp đồng tích hợp.

### 4.4. Xác định oracle cho từng test

Oracle là căn cứ để quyết định kết quả thực tế có đúng hay không. Mô hình cần giúp xác định những gì phải quan sát, chẳng hạn:

- Phản hồi API hoặc thông báo giao diện.
- Trạng thái nghiệp vụ được lưu sau thao tác.
- Thời hạn giữ chỗ hoặc thời điểm hủy.
- Khả năng một người dùng khác giữ chỗ sau khi chỗ được giải phóng.
- Sự kiện được phát ra cho dịch vụ liên quan.
- Không có chuyển tiếp trái phép hoặc dữ liệu trùng lặp.

Không phải mọi chi tiết nội bộ đều là oracle phù hợp. Nếu yêu cầu chỉ cam kết chỗ được xác nhận, test ở mức tích hợp có thể kiểm tra kết quả qua API và trạng thái nghiệp vụ. Một test đơn vị có thể kiểm tra hàm chuyển trạng thái nội bộ, nhưng cần có test ở mức hành vi để xác minh hệ thống thực sự đáp ứng quy tắc bên ngoài.

## 5. Vì sao sao chép mã triển khai thành mô hình có thể gây lỗi?

### 5.1. Cùng một sai sót xuất hiện ở cả mã và mô hình

Giả sử quy tắc quy định thời hạn giữ chỗ kết thúc khi `now >= holdUntil`. Mã triển khai lại dùng điều kiện `now > holdUntil`, khiến thanh toán đến đúng thời hạn vẫn được chấp nhận.

Nếu mô hình được tạo bằng cách chép điều kiện từ mã, nó cũng sẽ mô tả `now > holdUntil`. Test được sinh ra từ mô hình này có thể bỏ qua trường hợp `now = holdUntil`, hoặc kết luận sai rằng thanh toán tại thời điểm đó phải được chấp nhận. Khi đó, mô hình và chương trình đồng ý với nhau nhưng cả hai đều sai so với quy tắc nghiệp vụ.

Để tránh lỗi này, xác định điều kiện biên từ nguồn yêu cầu có thẩm quyền, ghi rõ dấu so sánh và thiết kế test tại đúng ranh giới. Nếu yêu cầu chưa xác định thời điểm bằng hạn được xem là còn hiệu lực hay đã hết hạn, phải làm rõ trước khi chốt oracle.

### 5.2. Mô hình trở nên mong manh khi mã được tái cấu trúc

Nếu mô hình chứa tên lớp, tên hàm, biến nội bộ và thứ tự lời gọi cụ thể, thay đổi kiến trúc có thể buộc phải sửa mô hình dù hành vi người dùng không đổi. Nhóm sẽ tốn công duy trì mô hình mà không tăng thêm hiểu biết về yêu cầu.

Mô hình hành vi nên thay đổi khi quy tắc, hợp đồng hoặc phạm vi hành vi thay đổi. Mô hình cấu trúc có thể thay đổi khi mã được tổ chức lại. Giữ rõ mục tiêu của từng mô hình giúp nhóm biết thay đổi nào thực sự cần cập nhật.

### 5.3. Mô hình quá chi tiết làm tăng số trường hợp mà không tăng giá trị

Một mô hình có thể tạo ra rất nhiều tổ hợp nếu đưa mọi biến nội bộ vào. Ví dụ, thêm vào mô hình mọi cờ cache, số lần retry của thư viện, tên hàng đợi và cột dữ liệu có thể làm số trạng thái tăng mạnh. Phần lớn tổ hợp đó không thay đổi hành vi nghiệp vụ đang kiểm tra.

Chỉ thêm một yếu tố khi nó làm thay đổi hành vi, rủi ro hoặc kết quả cần quan sát. Nếu chi tiết kỹ thuật có rủi ro riêng, tạo một mô hình kỹ thuật hoặc một nhóm test phù hợp với mục tiêu đó thay vì làm phức tạp mô hình nghiệp vụ.

### 5.4. Mô hình không có oracle rõ ràng

Một sơ đồ chỉ có các trạng thái và mũi tên nhưng không nêu điều kiện hoặc kết quả mong đợi sẽ khó chuyển thành test. Mỗi chuyển tiếp quan trọng nên có sự kiện, điều kiện bảo vệ, trạng thái sau và tác động quan sát được. Với chuyển tiếp bị từ chối, cần nói rõ hệ thống giữ nguyên trạng thái nào và phản hồi ra sao.

## 6. Quy trình tạo và duy trì mô hình độc lập với mã

Có thể dùng quy trình sau cho một chức năng hoặc một luồng nghiệp vụ:

1. **Chọn phạm vi:** xác định đối tượng, tác nhân, ranh giới hệ thống và hành vi cần xác minh.
2. **Thu thập nguồn có thẩm quyền:** đọc yêu cầu, tiêu chí chấp nhận, hợp đồng API, chính sách nghiệp vụ và tiêu chuẩn liên quan. Ghi lại phiên bản hoặc người xác nhận.
3. **Trích xuất quy tắc:** liệt kê trạng thái, sự kiện, điều kiện, giới hạn, hành động và kết quả quan sát được.
4. **Chọn mức trừu tượng:** giữ những khác biệt làm thay đổi hành vi; bỏ chi tiết nội bộ không liên quan đến mục tiêu kiểm thử.
5. **Biểu diễn mô hình:** chọn sơ đồ trạng thái, bảng quyết định, mô hình đầu vào/đầu ra, sơ đồ tương tác hoặc kết hợp các dạng.
6. **Kiểm tra tính nhất quán:** rà soát trạng thái không thể tới, chuyển tiếp không có điều kiện, điều kiện chồng lấn, trường hợp bị bỏ sót và bất biến.
7. **Xác nhận với người hiểu nghiệp vụ:** làm rõ các quy tắc mơ hồ trước khi chốt kết quả mong đợi.
8. **Suy ra test case:** chọn tiêu chí bao phủ, dữ liệu đại diện, giá trị biên, chuyển tiếp hợp lệ và không hợp lệ theo rủi ro.
9. **Đối chiếu với triển khai:** dùng mã và kiến trúc để tìm rủi ro cấu trúc hoặc đường đi cần bổ sung, nhưng kiểm tra hành vi dựa trên mô hình đã xác nhận.
10. **Quản lý thay đổi:** khi yêu cầu thay đổi, xác định mô hình, test case và lần chạy chịu ảnh hưởng; khi chỉ tái cấu trúc mã, xem xét test cấu trúc mà không tự động sửa quy tắc hành vi.

### 6.1. Kiểm tra chất lượng mô hình

Trước khi dùng mô hình để sinh test, hãy rà soát:

- **Đầy đủ trong phạm vi:** mọi trạng thái và sự kiện quan trọng của yêu cầu đều được thể hiện.
- **Rõ điều kiện:** mỗi chuyển tiếp có điều kiện đủ cụ thể để phân biệt trường hợp được phép và bị từ chối.
- **Nhất quán:** cùng một trạng thái và cùng một sự kiện không dẫn đến các kết quả mâu thuẫn nếu không có điều kiện phân biệt.
- **Có thể tới được:** trạng thái quan trọng có ít nhất một chuỗi sự kiện hợp lệ để đạt tới.
- **Có kết quả quan sát:** test có thể xác minh đầu ra hoặc trạng thái sau thao tác.
- **Có truy vết:** quy tắc và quyết định mô hình liên kết được với yêu cầu hoặc nguồn đã xác nhận.
- **Độc lập hợp lý:** mô hình không sao chép nguyên xi điều kiện hoặc cấu trúc mã mà chưa đối chiếu với yêu cầu.
- **Vừa đủ:** chi tiết được đưa vào vì có ảnh hưởng đến hành vi hoặc rủi ro cần kiểm tra.

Không phải mọi mô hình đều phải bao phủ toàn bộ sản phẩm. Cần ghi rõ giới hạn và các giả định. Một mô hình nhỏ nhưng đúng trong phạm vi đã nêu có giá trị hơn một sơ đồ lớn chứa nhiều giả định không được xác nhận.

### 6.2. Kiểm soát bùng nổ trạng thái

Khi có nhiều trạng thái, vai trò, phương thức thanh toán và mốc thời gian, số tổ hợp có thể tăng rất nhanh. Có thể kiểm soát bằng cách:

- Tách mô hình theo đối tượng hoặc luồng nghiệp vụ có ranh giới rõ.
- Gộp các trạng thái tương đương về hành vi trong phạm vi đang kiểm tra.
- Dùng phân lớp tương đương để chọn dữ liệu đại diện.
- Dùng giá trị biên tại các ngưỡng có rủi ro.
- Chọn bao phủ chuyển tiếp hoặc cặp chuyển tiếp theo mức độ quan trọng.
- Ưu tiên các tổ hợp có khả năng xảy ra và hậu quả lớn, đặc biệt ở thanh toán, quyền truy cập và dữ liệu không thể khôi phục.
- Dùng kỹ thuật tổ hợp như pairwise khi nhiều yếu tố độc lập tạo ra quá nhiều tổ hợp, nhưng vẫn giữ các trường hợp đặc biệt do rủi ro hoặc quy tắc nghiệp vụ yêu cầu.

Giảm số trường hợp phải dựa trên hiểu biết về hành vi. Không được loại bỏ một chuyển tiếp hiếm nhưng có hậu quả nghiêm trọng chỉ vì nó ít xuất hiện.

## 7. Truy vết giữa yêu cầu, mô hình và test case

Mô hình nên tạo thành cầu nối dễ kiểm tra giữa quy tắc nghiệp vụ và test case. Một chuỗi truy vết điển hình:

```text
Yêu cầu / Quy tắc nghiệp vụ
          |
          v
Trạng thái, sự kiện, điều kiện và bất biến
          |
          v
Mô hình hành vi đã được xác nhận
          |
          v
Tiêu chí bao phủ và test case
          |
          v
Kết quả thực thi, bằng chứng và lỗi
```

Ví dụ ma trận truy vết rút gọn:

| Quy tắc | Thành phần mô hình | Test case liên quan | Bằng chứng chính |
|---|---|---|---|
| R1: Chỉ chỗ trống mới được giữ | `AVAILABLE -> HELD` | TC-RES-001, TC-RES-008 | Kết quả giữ chỗ và số yêu cầu còn hiệu lực |
| R2: Giữ chỗ trong 5 phút | Thời hạn `holdUntil` | TC-RES-002, TC-RES-003, TC-RES-004 | Thời điểm tạo và thời điểm xử lý thanh toán |
| R3: Thanh toán trước hạn xác nhận | `HELD -> CONFIRMED` | TC-RES-002 | Trạng thái xác nhận và phản hồi |
| R4-R5: Hết hạn tại hoặc sau mốc | `HELD -> EXPIRED` | TC-RES-003, TC-RES-004 | Trạng thái hết hạn; không xác nhận chỗ |
| R6: Hủy trước giờ bắt đầu | `CONFIRMED -> CANCELLED` | TC-RES-005, TC-RES-006 | Kết quả hủy và trạng thái chỗ |
| R7: Yêu cầu cũ không thể xác nhận lại | Chuyển tiếp không hợp lệ từ `EXPIRED` hoặc `CANCELLED` | TC-RES-007 | Trạng thái cuối và kết quả từ chối |
| R8: Chỉ một yêu cầu giữ đồng thời được chấp nhận | Bất biến tính duy nhất | TC-RES-008 | Dữ liệu giữ chỗ cuối cùng |

Truy vết hai chiều giúp trả lời: một quy tắc đã có test nào xác minh chưa; và một test tồn tại vì quy tắc hoặc rủi ro nào? Khi quy tắc thay đổi, nhóm có thể tìm test bị ảnh hưởng. Khi test phát hiện lỗi, nhóm có thể xem mô hình đã thiếu chuyển tiếp, điều kiện hay bất biến nào.

Nếu test được bổ sung từ việc đọc mã mà không có quy tắc nghiệp vụ tương ứng, vẫn có thể giữ test đó khi nó kiểm tra rủi ro cấu trúc hoặc phòng ngừa hồi quy. Hãy ghi rõ mục tiêu của nó để người đọc không nhầm đây là một quy tắc nghiệp vụ đã được xác nhận.

## 8. Các dạng mô hình thường gặp và khi nào dùng

| Dạng mô hình | Biểu diễn | Phù hợp với câu hỏi |
|---|---|---|
| Mô hình trạng thái | Trạng thái, sự kiện, điều kiện và chuyển tiếp | Quy trình có vòng đời như đơn hàng, đặt chỗ, phiên đăng nhập |
| Bảng quyết định | Tổ hợp điều kiện và hành động | Quy tắc có nhiều điều kiện, quyền, mức phí hoặc chính sách |
| Mô hình đầu vào/đầu ra | Đầu vào, điều kiện và đầu ra tương ứng | API, phép tính, bộ chuyển đổi dữ liệu và chức năng thuần |
| Sơ đồ hoạt động | Luồng công việc, rẽ nhánh, điểm đồng bộ | Quy trình nhiều bước hoặc nhiều vai trò |
| Sơ đồ tương tác | Thứ tự thông điệp giữa các tác nhân hoặc hệ thống | Tích hợp, gọi dịch vụ, phản hồi bất đồng bộ |
| Mô hình dữ liệu và ràng buộc | Thực thể, quan hệ, miền giá trị và bất biến | Kiểm tra tính hợp lệ và nhất quán của dữ liệu |

Có thể kết hợp các dạng mô hình. Ví dụ, dùng sơ đồ trạng thái để mô tả vòng đời đặt chỗ, bảng quyết định cho điều kiện thanh toán và sơ đồ tương tác để kiểm tra việc nhận thông báo từ cổng thanh toán. Mỗi mô hình nên có phạm vi rõ và liên kết với cùng bộ quy tắc nguồn.

## 9. Những nhầm lẫn thường gặp

**“Mô hình càng giống mã nguồn thì càng chính xác.”** Độ chính xác phải được đánh giá bằng mức độ mô tả đúng quy tắc và hành vi cần kiểm tra. Chi tiết mã không bảo đảm mô hình đúng nghiệp vụ.

**“Mô hình chỉ là sơ đồ để trình bày.”** Mô hình kiểm thử phải có đủ điều kiện, sự kiện, trạng thái hoặc đầu ra để suy ra test case và oracle. Một hình minh họa không có kết quả mong đợi chưa phải mô hình kiểm thử hữu ích.

**“Chỉ cần kiểm tra mọi trạng thái.”** Một trạng thái có thể đạt được bằng nhiều chuyển tiếp. Lỗi thường nằm ở điều kiện chuyển tiếp, thứ tự sự kiện hoặc ranh giới thời gian. Cần chọn tiêu chí bao phủ phù hợp.

**“Mô hình phải chứa mọi chi tiết triển khai.”** Chỉ đưa chi tiết kỹ thuật vào khi nó liên quan đến mục tiêu kiểm thử. Những rủi ro cấu trúc có thể được mô hình hóa riêng.

**“Mô hình và mã cho kết quả giống nhau thì hệ thống đúng.”** Cả hai có thể cùng xuất phát từ một giả định sai. Đối chiếu với yêu cầu, chính sách và người có thẩm quyền nghiệp vụ để kiểm tra tính độc lập của oracle.

**“Mọi hành vi chưa được mô tả đều có thể tự suy ra.”** Nếu quy tắc chưa rõ, ghi câu hỏi hoặc giả định và yêu cầu xác nhận. Không biến phán đoán của người kiểm thử thành cam kết sản phẩm.

## 10. Tự kiểm tra kiến thức

1. Yêu cầu quy định thanh toán tại đúng thời hạn giữ chỗ phải bị từ chối. Vì sao mô hình chép điều kiện từ mã có thể bỏ sót lỗi này?
2. Một sơ đồ có đủ các trạng thái `AVAILABLE`, `HELD` và `CONFIRMED`, nhưng chưa mô tả sự kiện hết hạn. Sơ đồ đó đã đủ để kiểm thử vòng đời giữ chỗ chưa? Vì sao?
3. Khi mã được tái cấu trúc nhưng quy tắc nghiệp vụ không đổi, phần nào nên ổn định và phần nào có thể cần cập nhật?
4. Vì sao bao phủ trạng thái không thay thế bao phủ chuyển tiếp?
5. Hai người dùng đồng thời giữ cùng một chỗ. Cần kiểm tra bất biến nào và quan sát bằng chứng gì?

**Gợi ý trả lời:**

1. Mã có thể dùng sai toán tử `>` thay vì `>=`; mô hình sao chép mã sẽ lặp lại điều kiện sai và bỏ qua trường hợp đúng tại mốc. Điều kiện phải được xác định từ quy tắc có thẩm quyền.
2. Chưa đủ. Sự kiện hết hạn tạo chuyển tiếp quan trọng và có thể làm chỗ được giải phóng; cần mô tả điều kiện thời gian và kết quả mong đợi.
3. Mô hình hành vi và test dựa trên yêu cầu nên ổn định nếu hành vi không đổi. Mô hình cấu trúc, test phụ thuộc chi tiết nội bộ và các kiểm tra bao phủ mã có thể cần cập nhật.
4. Đạt được mọi trạng thái không có nghĩa mọi cách chuyển giữa các trạng thái đã được kiểm tra. Lỗi có thể nằm trong điều kiện hoặc hành động của một chuyển tiếp.
5. Bất biến là tối đa một yêu cầu giữ chỗ còn hiệu lực cho một chỗ. Cần quan sát số yêu cầu được chấp nhận, trạng thái cuối và dữ liệu giữ chỗ hiệu lực.

## 11. Ghi nhớ khi mô hình hóa hành vi

- Mô hình kiểm thử biểu diễn hành vi cần xác minh ở mức trừu tượng có chủ đích.
- Dùng yêu cầu, quy tắc nghiệp vụ và hợp đồng làm nguồn xác định hành vi; dùng mã để bổ sung góc nhìn cấu trúc và rủi ro kỹ thuật.
- Mô hình hóa trạng thái, sự kiện, điều kiện, kết quả quan sát được và bất biến.
- Kiểm tra cả trạng thái, chuyển tiếp hợp lệ, chuyển tiếp không hợp lệ và giá trị biên.
- Tránh sao chép điều kiện và cấu trúc mã thành chuẩn hành vi độc lập.
- Giữ truy vết từ yêu cầu đến mô hình, test case, bằng chứng và lỗi để mô hình có thể được xem xét khi quy tắc thay đổi.
