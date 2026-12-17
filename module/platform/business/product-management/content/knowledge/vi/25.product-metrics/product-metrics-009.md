# Kiểm tra chất lượng dữ liệu, trùng sự kiện và thay đổi định nghĩa

> **Trọng tâm bài học:** Kiểm chứng chất lượng dữ liệu, xử lý trùng đúng đơn vị nghiệp vụ và phân biệt thay đổi hành vi với thay đổi cách đo. **Nguyên tắc cốt lõi:** Chỉ dùng một chỉ số để quyết định khi có thể tái lập kết quả theo hợp đồng đo lường, đồng thời công bố phiên bản định nghĩa và những phần dữ liệu chưa đáng tin.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Viết hợp đồng đo lường đủ rõ để người khác tính lại cùng một chỉ số.
- Chọn phép kiểm tra chất lượng phù hợp với mức hạt dữ liệu, thời gian và nguồn sự thật.
- Phân biệt gửi lại cùng sự kiện, phát sinh nhiều sự kiện cho cùng hành động và nhân dòng khi xử lý dữ liệu.
- Đề xuất quy tắc chống trùng có thể kiểm toán, thay vì dùng `DISTINCT` như một cách chữa chung.
- Quản lý phiên bản định nghĩa và giải thích đâu là thay đổi sản phẩm, đâu là thay đổi cách đo.
- Chọn cách sử dụng hoặc tạm ngưng sử dụng chỉ số khi dữ liệu có vấn đề.

## 1. Chất lượng dữ liệu nằm trong chuỗi quyết định sản phẩm

Một chỉ số tăng có thể phản ánh sản phẩm tạo ra nhiều giá trị hơn. Nó cũng có thể xuất hiện vì ứng dụng gửi lại sự kiện, một phép nối nhân số dòng hoặc nhóm vừa nới điều kiện tính chỉ số. Trước khi ưu tiên tính năng, đánh giá đợt ra mắt hay điều chỉnh lộ trình, người quản lý sản phẩm cần phân biệt được các nguyên nhân này.

Bài học tập trung vào ba việc: kiểm tra dữ liệu có đủ tin cậy cho quyết định hay không, xử lý trùng sự kiện mà không xóa nhầm hành vi thật, và giữ khả năng so sánh khi định nghĩa chỉ số thay đổi. Các số liệu bên dưới là tình huống học tập giả định, không phải chuẩn ngành.

Một chuỗi đo lường thường có dạng:

```mermaid
flowchart TD
    A["Hành động hoặc chuyển trạng thái nghiệp vụ"] --> B["Phát sự kiện theo hợp đồng"]
    B --> C["Tiếp nhận và giữ dữ liệu thô"]
    C --> D{"Khóa, cấu trúc và nội dung hợp lệ?"}
    D -->|Không| Q["Cách ly, điều tra và báo phạm vi ảnh hưởng"]
    D -->|Có| E["Chống trùng kỹ thuật và nghiệp vụ"]
    E --> F["Nối dữ liệu đúng mức hạt"]
    F --> G["Tính chỉ số theo phiên bản định nghĩa"]
    G --> H{"Đã đủ độ chín và đối soát?"}
    H -->|Chưa| T["Công bố tạm tính hoặc chặn kết luận"]
    H -->|Rồi| I["Công bố bản chốt có thể truy vết"]
    I --> J["Đánh giá sản phẩm và ra quyết định"]
```

Sai lệch có thể xuất hiện ở bất kỳ bước nào. Vì vậy, thấy dashboard bất thường chưa đủ để kết luận đội phân tích viết sai truy vấn hoặc người dùng đổi hành vi.

Có ba lớp cần phân biệt:

| Lớp | Câu hỏi kiểm tra | Ví dụ vấn đề |
| --- | --- | --- |
| Ghi nhận | Dữ liệu có phản ánh sự kiện đã xảy ra không? | Một phiên bản ứng dụng không gửi sự kiện xác nhận. |
| Biến đổi | Các bản ghi có được xử lý đúng không? | Một đơn đặt lịch có ba thông báo, phép nối tạo ba dòng đặt lịch. |
| Ý nghĩa | Con số có đúng điều mà người ra quyết định đang hiểu không? | Dashboard gọi là “thành công” nhưng vừa đổi từ đã xác nhận sang chỉ mới gửi yêu cầu. |

Dữ liệu hợp lệ về cấu trúc vẫn có thể sai ý nghĩa. Một trường `status` chứa giá trị cho phép chưa chứng minh rằng trạng thái đó thể hiện giá trị người dùng nhận được. Ngược lại, chỉ số giảm không tự chứng minh dữ liệu bị lỗi. Nếu nguồn nghiệp vụ, dữ liệu sự kiện và phản hồi người dùng cùng cho thấy giảm, cần xem xét vấn đề sản phẩm thật.

**Nguyên tắc làm việc:** kiểm tra độ tin cậy trước khi giải thích nguyên nhân; công bố mức độ tin cậy cùng con số; giữ lại dữ liệu gốc để có thể tính lại.

## 2. Bắt đầu bằng hợp đồng đo lường

Hợp đồng đo lường là mô tả được thống nhất về thứ đang được đo, dữ liệu cần có và cách xử lý ngoại lệ. Nó nối mục tiêu sản phẩm với quy tắc tính cụ thể. Một tên như “tỷ lệ chuyển đổi” chưa phải hợp đồng.

### 2.1. Ví dụ xuyên suốt: tỷ lệ hoàn tất đặt lịch

Giả sử sản phẩm ĐặtHẹn muốn biết người bắt đầu quy trình đặt lịch có hoàn tất trong vòng 24 giờ hay không.

| Thành phần | Quy ước của ví dụ |
| --- | --- |
| Câu hỏi sản phẩm | Quy trình đặt lịch có giúp người dùng đi từ bắt đầu đến được xác nhận không? |
| Mã định nghĩa | `booking_completion_24h_v1` |
| Đơn vị đếm | Một lượt quy trình, định danh bằng `checkout_id`; không phải một người dùng hay một dòng sự kiện. |
| Mẫu số | Số `checkout_id` hợp lệ bắt đầu trong ngày D, lấy lần bắt đầu hợp lệ đầu tiên của từng lượt. |
| Tử số | Trong chính mẫu số đó, số `checkout_id` có xác nhận nghiệp vụ từ máy chủ, với thời gian xác nhận nằm từ lúc bắt đầu đến trước mốc đủ 24 giờ. |
| Loại trừ | Dữ liệu môi trường thử nghiệm và tài khoản thử nghiệm được xác định bằng quy tắc đã lưu phiên bản. Không loại người rời quy trình hoặc đặt lịch thất bại. |
| Múi giờ và khoảng ngày | Ngày D theo `Asia/Ho_Chi_Minh`, từ 00:00 của D đến trước 00:00 ngày kế tiếp. Thời điểm gốc được lưu rõ múi giờ để quy đổi nhất quán. |
| Cửa sổ kết quả | `[started_at, started_at + 24 giờ)` cho từng lượt; xác nhận trước lúc bắt đầu là lỗi cần điều tra. |
| Nguồn xác nhận | Chuyển trạng thái nghiệp vụ ở máy chủ; màn hình “thành công” phía ứng dụng chỉ hỗ trợ chẩn đoán. |
| Quan hệ đối tượng | Trong ví dụ, một `checkout_id` tạo tối đa một đặt lịch và chỉ có một lần hoàn tất được tính. |
| Hủy sau xác nhận | Vẫn tính là đã hoàn tất quy trình; đo hủy lịch bằng chỉ số riêng. Đây chưa phải tỷ lệ lịch được thực hiện. |
| Thời điểm chốt | Báo cáo sớm gắn nhãn tạm tính. Bản chốt dự kiến lúc 08:00 ngày D+2, sau khi cửa sổ 24 giờ kết thúc cho mọi lượt của D và kiểm tra dữ liệu đến muộn đạt yêu cầu. |

Công thức:

\[
\text{Tỷ lệ hoàn tất 24 giờ} = \frac{\text{Số lượt trong cohort D có xác nhận hợp lệ trong 24 giờ}}{\text{Số lượt bắt đầu hợp lệ trong cohort D}} \times 100\%
\]

“Cohort D” ở đây là nhóm lượt bắt đầu trong ngày D. Một lượt bắt đầu cuối ngày D và xác nhận đầu ngày D+1 vẫn có thể thuộc tử số của cohort D. Lấy mọi xác nhận trong ngày D chia cho mọi lượt bắt đầu trong ngày D là một chỉ số khác, không phải công thức trên.

Nếu mẫu số bằng 0, kết quả là không xác định hoặc không có dữ liệu, không tự gán thành 0%. Nếu có dữ liệu đến muộn sau bản chốt, quy trình cần cho phép sửa lại và ghi nhận lần sửa; lịch chốt không phải bằng chứng rằng dữ liệu đã đầy đủ.

### 2.2. Phân biệt các định danh và phiên bản

| Trường hoặc khái niệm | Ý nghĩa | Điều không được suy ra |
| --- | --- | --- |
| `event_id` | Định danh một sự kiện logic; lần gửi lại của cùng sự kiện giữ cùng ID. | Hai ID khác nhau chưa chắc là hai hành động nghiệp vụ khác nhau. |
| `checkout_id` | Định danh lượt quy trình đang được đo. | Hai lượt của cùng người không được tự động gộp thành một. |
| `booking_id` | Định danh đặt lịch trong hệ thống nghiệp vụ. | Mọi thay đổi của cùng đặt lịch không phải đều là sự kiện trùng. |
| `event_time` | Thời điểm sự kiện nghiệp vụ xảy ra theo nguồn đã quy định. | Không mặc nhiên đáng tin nếu lấy từ đồng hồ thiết bị sai lệch. |
| `ingested_at` | Thời điểm hệ thống tiếp nhận ghi nhận bản tin. | Không thay thế thời điểm nghiệp vụ chỉ để làm biểu đồ đẹp hơn. |
| `schema_version` | Phiên bản cấu trúc bản tin, kiểu và ý nghĩa các trường. | Không đủ để biết công thức chỉ số trên dashboard. |
| `metric_definition_version` | Phiên bản quy tắc tính, gồm đối tượng, bộ lọc, cửa sổ và nguồn. | Không nhất thiết là một trường của mọi sự kiện; có thể được quản lý trong định nghĩa chỉ số và kết quả tổng hợp. |

Định danh cần có phạm vi duy nhất được ghi rõ, chẳng hạn toàn hệ thống hoặc trong từng nguồn phát. Nếu ID chỉ duy nhất trong một nguồn, khóa kỹ thuật phải gồm nguồn đó. Với sản phẩm nhiều tổ chức khách hàng, cần xác định ID có thể trùng giữa các tổ chức hay không.

## 3. Thiết kế phép kiểm tra chất lượng theo rủi ro quyết định

Không có một điểm “data quality” duy nhất chứng minh mọi chỉ số đều đúng. Cần chọn phép kiểm tra gắn với sai lầm mà nhóm muốn tránh.

| Khía cạnh | Phép kiểm tra gợi ý | Điểm cần thận trọng |
| --- | --- | --- |
| Đủ trường | Tỷ lệ bản ghi thiếu `event_id`, khóa nghiệp vụ, thời gian hoặc trường bắt buộc theo phiên bản. | Có đủ trường không chứng minh đã nhận đủ sự kiện. |
| Hợp lệ | Kiểu dữ liệu, tập trạng thái, múi giờ, khoảng thời gian và quan hệ giữa các trường đúng hợp đồng. | Giá trị nằm trong danh sách cho phép vẫn có thể được gửi sai lúc. |
| Duy nhất | Đếm phần dư theo `event_id` và theo khóa nghiệp vụ riêng biệt. | Cần quy định mức hạt trước khi coi bản ghi lặp là lỗi. |
| Đầy đủ về sự kiện | Đối soát với nguồn nghiệp vụ độc lập hoặc tập hành động kiểm thử đã biết. | Không thể chứng minh không mất sự kiện bằng cách chỉ nhìn các sự kiện đã nhận. |
| Kịp thời | Độ trễ tiếp nhận, phân vị độ trễ và độ mới của từng nguồn hoặc phân vùng. | Một nguồn còn hoạt động có thể che một nền tảng đã ngừng gửi. |
| Nhất quán | Tử số thuộc mẫu số; khóa liên kết có tồn tại; trạng thái và thời gian khớp quy tắc nghiệp vụ. | Cửa sổ hoặc mức hạt khác nhau có thể tạo mâu thuẫn giả. |
| Có thể truy vết | Từ một ô dashboard tìm được phiên bản công thức, thời điểm chạy và tập bản ghi đầu vào. | Một con số không thể tái lập rất khó dùng để xử lý tranh luận. |

Tài liệu chính thức [dbt: Data tests](https://docs.getdbt.com/docs/build/data-tests) minh họa các kiểm tra `unique`, `not_null`, `accepted_values` và `relationships`. Đây là kiểm tra các điều kiện cụ thể, không phải chứng nhận rằng dữ liệu đã phản ánh đầy đủ mọi hành vi.

### 3.1. Mẫu số của chỉ số chất lượng cũng phải rõ

Ví dụ, với một tập N dòng sự kiện hợp lệ đã nhận trong phạm vi kiểm tra:

\[
\text{Tỷ lệ dòng dư theo event\_id} = \frac{N - \text{số event\_id duy nhất}}{N} \times 100\%
\]

Đây là phần dòng dư nếu mục tiêu là giữ một dòng cho mỗi ID. Nó khác “tỷ lệ ID bị lặp”: một ID lặp 100 lần và 100 ID mỗi ID lặp hai lần tạo các kết quả khác nhau theo hai cách đo.

Nếu ID có phạm vi theo nguồn hoặc tổ chức, thay `event_id` bằng khóa hợp lệ tương ứng. Bản ghi thiếu ID cần được báo cáo riêng, không để cách đếm giá trị rỗng làm chúng biến mất khỏi báo cáo.

Với kiểm tra tính đầy đủ, có thể dùng:

\[
\text{Độ phủ sự kiện} = \frac{\text{Số chuyển trạng thái kỳ vọng có sự kiện tương ứng}}{\text{Số chuyển trạng thái kỳ vọng từ nguồn đối soát}} \times 100\%
\]

Nguồn đối soát phải khớp khoảng thời gian, đối tượng và trạng thái với nguồn sự kiện. Bảng trạng thái hiện tại có thể không còn cho biết một lịch đã từng được xác nhận rồi bị hủy. Khi đo chuyển trạng thái, lịch sử thay đổi hoặc nhật ký nghiệp vụ thích hợp hơn một ảnh chụp trạng thái hiện tại.

### 3.2. Kiểm tra theo phân khúc, không chỉ tổng toàn sản phẩm

Phân rã tối thiểu theo các chiều có khả năng làm thay đổi cách ghi nhận: nền tảng, phiên bản ứng dụng, nguồn phát, quốc gia hoặc múi giờ, nhóm thử nghiệm và phiên bản schema. Chỉ giữ những chiều cần cho chẩn đoán; tránh đưa thông tin cá nhân không cần thiết vào nhật ký kiểm tra.

Ví dụ, tổng xác nhận không đổi có thể che việc Android mất 20% sự kiện trong khi web tăng người dùng thật. Nếu nhóm thử nghiệm bị mất sự kiện nhiều hơn nhóm đối chứng, kết quả thử nghiệm có thể sai ngay cả khi tổng tỷ lệ thiếu toàn hệ thống còn thấp.

Ngưỡng cảnh báo cần dựa trên lịch sử, quy mô mẫu, tính mùa vụ và tác động tới quyết định. Một quy tắc cấu trúc như “khóa bắt buộc không được rỗng” có thể là điều kiện chặn cứng. Một cảnh báo “khối lượng giảm” thường cần dải kỳ vọng theo ngày trong tuần. Các mức 1% hay 5% chỉ có ý nghĩa khi nhóm giải thích được vì sao chấp nhận chúng; chúng không phải tiêu chuẩn dùng chung.

## 4. Trùng sự kiện có nhiều nguyên nhân khác nhau

### 4.1. Gửi lại cùng sự kiện

Máy chủ đã nhận bản tin nhưng ứng dụng không nhận được phản hồi, nên ứng dụng thử gửi lại. Hai bản tin có cùng `event_id` và cùng nội dung nghiệp vụ có thể chỉ phản ánh một sự kiện logic.

Cách xử lý cần giữ nguyên ID qua các lần gửi lại, và nơi tiếp nhận hoặc nơi tổng hợp phải chịu được việc nhận nhiều lần. Nhận lại một bản tin không được làm tổng tăng thêm lần nữa. Không nên phụ thuộc hoàn toàn vào giả định rằng kết nối mạng hoặc hàng đợi chỉ giao đúng một lần.

### 4.2. Tạo hai sự kiện khác ID cho cùng một hành động

Hai bộ xử lý cùng phát `booking_confirmed`, hoặc một lần tải lại màn hình tạo ID mới cho xác nhận cũ. Chống trùng theo `event_id` sẽ bỏ sót trường hợp này.

Cần khóa nghiệp vụ phù hợp. Trong ví dụ một lượt chỉ hoàn tất một lần, có thể dùng `checkout_id` cùng loại chuyển trạng thái. Với hệ thống cho phép hủy rồi xác nhận lại hợp lệ, chỉ dùng `booking_id` và tên sự kiện sẽ xóa nhầm lần chuyển trạng thái sau. Khi đó cần số lần chuyển trạng thái, ID giao dịch hoặc một định danh nghiệp vụ tương đương.

### 4.3. Ứng dụng và máy chủ cùng ghi nhận một kết quả

Một sự kiện cho biết màn hình xác nhận đã hiển thị; sự kiện còn lại cho biết hệ thống đã xác nhận lịch. Hai sự kiện này có thể đều hợp lệ nhưng không nên cộng chúng thành hai lượt hoàn tất.

Quy định rõ nguồn có thẩm quyền cho từng chỉ số. Nguồn phía ứng dụng vẫn hữu ích để đo trải nghiệm hiển thị và phát hiện trường hợp máy chủ đã xác nhận nhưng người dùng không thấy kết quả.

### 4.4. Dữ liệu không trùng ở nguồn nhưng bị nhân khi nối bảng

Giả sử một lượt đặt lịch có ba dòng nhắc lịch. Nối bảng lượt đặt lịch với bảng nhắc lịch tạo ba dòng. `COUNT(*)` lúc này đếm dòng sau phép nối, không còn đếm lượt đặt lịch.

Cách khắc phục là tổng hợp bảng con về đúng mức hạt trước khi nối, dùng điều kiện kiểm tra tồn tại khi chỉ cần biết có hay không, hoặc đếm đúng khóa của chỉ số sau khi kiểm tra quan hệ dữ liệu. Dùng `COUNT(DISTINCT checkout_id)` có thể phù hợp với số lượt, nhưng không tự sửa được tổng doanh thu bị nhân hoặc khóa nối sai.

### 4.5. Hành động lặp hợp lệ bị hiểu nhầm là trùng

Một người tạo hai lượt đặt lịch thật trong hai phút là hai lượt hợp lệ. Hai người có thể nhấn cùng nút gần như đồng thời. Quy tắc “cùng người, cùng tên sự kiện, trong năm giây thì xóa bớt” chỉ là suy đoán nếu không có bảo đảm nghiệp vụ.

Nếu phải dùng cửa sổ thời gian vì hệ thống cũ thiếu ID, cần công bố đó là biện pháp tạm thời, ước lượng nguy cơ gộp nhầm và kiểm tra trên mẫu có thể đối soát. Không dùng kết quả như dữ liệu chính xác tuyệt đối.

## 5. Quy trình chống trùng có thể kiểm toán

### Bước 1: Giữ dữ liệu thô

Lưu bản tin gốc theo chính sách truy cập và lưu giữ phù hợp. Không xóa bản thô chỉ để dashboard hết tăng. Ghi thời điểm tiếp nhận, nguồn phát và thông tin đủ để điều tra, nhưng không thu thập thêm dữ liệu cá nhân không cần thiết.

### Bước 2: Tách kiểm tra cấu trúc khỏi chống trùng

Bản ghi thiếu khóa, thời gian không giải thích được hoặc sai cấu trúc đi vào vùng cách ly có theo dõi. Không im lặng loại chúng rồi tuyên bố tập còn lại đầy đủ. Theo dõi cả số lượng, tỷ lệ và phân khúc bị ảnh hưởng.

### Bước 3: Kiểm tra xung đột cùng ID

Cùng `event_id` nhưng khác `booking_id`, thời gian nghiệp vụ hoặc giá trị quan trọng không phải trường hợp gửi lại an toàn để tùy ý giữ một dòng. Đó là vi phạm hợp đồng hoặc bản sửa chưa có cơ chế phiên bản.

So sánh nội dung nghiệp vụ chuẩn hóa; bỏ qua các trường vận chuyển được phép khác nhau như thời điểm nhận. Với xung đột thật, cách ly nhóm bản ghi, điều tra nguồn và gắn mức độ không chắc chắn cho chỉ số liên quan. Nếu hệ thống cho phép sửa sự kiện, cơ chế số phiên bản và quy tắc hiệu lực phải được định nghĩa trước.

### Bước 4: Chống trùng kỹ thuật rồi kiểm tra khóa nghiệp vụ

Với các bản gửi lại tương đương, chọn một bản đại diện theo quy tắc xác định được, ví dụ bản nhận đầu tiên. Sau đó kiểm tra nhiều ID có cùng khóa nghiệp vụ hay không. Lựa chọn bản đại diện chỉ an toàn khi các bản đã thống nhất về trường dùng để tính chỉ số.

Một luồng xử lý minh họa:

```text
Bản ghi thô
  → phân loại hợp lệ / lỗi cấu trúc
  → nhóm theo khóa sự kiện và kiểm tra xung đột nội dung
  → giữ một bản cho mỗi sự kiện tương đương
  → nhóm theo khóa nghiệp vụ của chỉ số
  → xác định bản lặp nghiệp vụ / hành động lặp hợp lệ / trường hợp cần điều tra
  → tạo tập chuẩn hóa có nguồn gốc và lý do loại từng bản
```

Không áp dụng một khóa chống trùng cho mọi loại sự kiện. Khóa của “mở màn hình”, “hoàn tất thanh toán” và “chuyển trạng thái đặt lịch” có thể khác nhau.

### Bước 5: Làm cho tổng hợp có tính lũy đẳng

Tính lũy đẳng nghĩa là xử lý lại cùng đầu vào không làm thay đổi kết quả chỉ vì nó được xử lý thêm lần nữa. Tập sự kiện đã sạch chưa đủ nếu tiến trình tổng hợp mỗi lần chạy lại đều cộng thêm vào tổng cũ.

Nhóm dữ liệu cần xác định cách ghi đè theo khóa, tính lại phân vùng hoặc cập nhật có kiểm soát. Cần kiểm tra việc nhận lại bản tin sau nhiều ngày, xử lý lại dữ liệu lịch sử và chạy lại tác vụ sau lỗi, không chỉ trường hợp hai bản đến sát nhau.

### Bước 6: Công bố tác động

Lưu số dòng đầu vào, số bị cách ly, số dư kỹ thuật, số dư nghiệp vụ và số đơn vị cuối cùng. Ghi phiên bản quy tắc xử lý, thời điểm chạy và phạm vi đã tính lại. Những thông tin này giúp giải thích vì sao dashboard thay đổi sau sửa lỗi mà không gán thay đổi đó cho hành vi người dùng.

## 6. Sản phẩm mẫu: kiểm toán tỷ lệ hoàn tất ĐặtHẹn

### 6.1. Đầu vào và tính toán: từ 24% xuống 18%

Xét cohort có **1.000 lượt bắt đầu hợp lệ**, đã chống trùng mẫu số. Toàn bộ dữ liệu trong tình huống đã đến đủ tại thời điểm kiểm tra. Các xác nhận dưới đây đều thuộc cohort này, đúng schema, không xung đột nội dung, đúng khoảng 24 giờ và không có trường hợp bị loại khác.

| Tầng xử lý xác nhận trong 24 giờ | Kết quả |
| --- | ---: |
| Số dòng thô sau bộ lọc phạm vi | 240 |
| Số khóa sự kiện duy nhất sau xử lý gửi lại | 200 |
| Số lượt hoàn tất duy nhất sau xử lý lặp nghiệp vụ | 180 |

Phân tích:

- Có **40 dòng dư kỹ thuật**: `240 − 200 = 40`.
- Trong 200 sự kiện logic còn lại, có **20 sự kiện dư nghiệp vụ** so với 180 lượt hoàn tất. Ví dụ hai nơi cùng tạo ID mới cho cùng một lần xác nhận.
- Tổng phần dòng dư đối với mục tiêu đếm lượt hoàn tất là **60**, bằng `240 − 180`. Hai tầng xử lý được áp dụng tuần tự nên 40 và 20 không bị tính chồng trong tình huống này.
- Đếm dòng thô cho kết quả `240 / 1.000 = 24%`.
- Chỉ chống trùng `event_id` cho kết quả `200 / 1.000 = 20%`, vẫn sai với chỉ số đếm lượt.
- Kết quả theo hợp đồng là `180 / 1.000 = 18%`.

Tỷ lệ dòng dư theo khóa sự kiện là `40 / 240 ≈ 16,67%`. Tỷ lệ dư nghiệp vụ ở tầng sau là `20 / 200 = 10%`. Tổng phần dòng dư so với mức hạt cuối cùng là `60 / 240 = 25%`. Không cộng `16,67% + 10%`, vì hai tỷ lệ dùng hai mẫu số khác nhau.

Chênh lệch từ 24% xuống 18% là **6 điểm phần trăm**. Con số 24% cao hơn kết quả đúng khoảng **33,33% tương đối**, vì `(24 − 18) / 18 ≈ 33,33%`. Đây là mức phóng đại do cách đo, không phải sản phẩm vừa mất 6 điểm phần trăm chuyển đổi sau khi sửa dữ liệu.

Để kết luận 18% đáng tin trong thực tế, vẫn phải kiểm tra tính đầy đủ và mẫu số. Chống trùng chỉ xử lý phần ghi nhận thừa; nó không khôi phục các xác nhận đã bị mất.

### 6.2. Sản phẩm bàn giao đầu-cuối

Trong ca học tập này, bổ sung một đầu vào đối soát độc lập: nhật ký chuyển trạng thái của máy chủ có đúng 1.000 lượt bắt đầu và 180 lượt xác nhận đủ điều kiện; danh sách khóa khớp với tập đã chuẩn hóa, không chỉ khớp tổng. Giả định các kiểm tra khác đều đạt như mục 6.1. Đây là dữ kiện giả định để khép kín ca, không phải kết quả kiểm tra hệ thống thực.

PM, người phân tích và kỹ sư có thể bàn giao phiếu kết quả hoàn chỉnh sau, thay vì chỉ gửi một ô “18%”:

| Trường bàn giao | Giá trị hoặc quy tắc đã chốt cho ca |
| --- | --- |
| Câu hỏi, phạm vi | Hoàn tất quy trình đặt lịch trong 24 giờ của cohort bắt đầu ngày D; loại dữ liệu thử nghiệm theo hợp đồng mục 2.1. |
| Định nghĩa và mức hạt | `booking_completion_24h_v1`; một `checkout_id` hợp lệ là một đơn vị, một lượt hoàn tất được tính tối đa một lần. |
| Khóa và nguồn | Khóa kỹ thuật `(source, event_id)` theo phạm vi ID của nguồn; khóa hoàn tất nghiệp vụ `(checkout_id, booking_confirmed)`. Chỉ xác nhận máy chủ thuộc nguồn có thẩm quyền được tính. |
| Thời gian | Cohort theo `Asia/Ho_Chi_Minh`; xác nhận thuộc `[started_at, started_at + 24 giờ)`. Chốt dự kiến 08:00 D+2 chỉ khi kiểm tra độ trễ và đối soát đạt. |
| Đầu vào và số loại | 1.000 lượt mẫu số duy nhất; 240 dòng xác nhận đúng phạm vi → 200 sự kiện logic → 180 lượt hoàn tất; 40 dư kỹ thuật, 20 dư nghiệp vụ, 0 xung đột theo giả định ca. |
| Đối soát | Danh sách 1.000 khóa bắt đầu và 180 khóa hoàn tất khớp nhật ký nghiệp vụ độc lập; không còn khóa kỳ vọng bị thiếu trong phạm vi ca. |
| Đầu ra | Tử số 180; mẫu số 1.000; tỷ lệ 18%; nhãn “đã đối soát” cho cohort D tại lần chạy chốt D+2, nếu mọi điều kiện trên vẫn đúng. |
| Khả năng tái lập | Lưu tham chiếu tập thô, phiên bản thực thi chống trùng, danh sách và lý do loại 60 dòng dư, mốc đầu vào và thời điểm chạy thực tế. Chạy lại cùng đầu vào phải vẫn ra 180/1.000. |
| Kết luận được phép | Giá trị 24% trước sửa bị phóng đại 6 điểm phần trăm. Công bố 18% theo cùng định nghĩa v1; chưa kết luận sản phẩm tốt lên hay xấu đi từ việc sửa này. |
| Người chịu trách nhiệm | PM duyệt ý nghĩa và thông báo cho người dùng báo cáo; nhóm dữ liệu xác nhận tính lại và đối soát; kỹ sư sửa cơ chế gửi lặp. Khi áp dụng thật phải gán người cụ thể cho từng vai trò. |

**Bảng nghiệm thu Given–When–Then và nhánh ngoại lệ:** Các hàng ngoại lệ mô tả cách xử lý khi đầu vào thay đổi, không cộng thêm bản ghi vào bộ 240 dòng của ca đã chốt.

| Given: điều kiện đầu vào | When: thao tác | Then: kết quả bắt buộc |
| --- | --- | --- |
| Hai bản gửi cùng khóa sự kiện, trường nghiệp vụ giống nhau, chỉ khác thời điểm tiếp nhận | Xử lý lại cả hai bản | Giữ một sự kiện logic; lưu dấu dòng dư; tổng hợp không tăng khi chạy lại. |
| Hai ID sự kiện khác nhau nhưng cùng lượt hoàn tất đã được xác minh | Tính chỉ số theo lượt | Tầng sự kiện có hai ID, nhưng tử số chỉ có một `checkout_id`; không gộp các lượt khác nhau của cùng người. |
| Cùng khóa sự kiện nhưng hai `booking_id` khác nhau | Kiểm tra xung đột | Cách ly nhóm xung đột và chặn bản chốt bị ảnh hưởng; không tùy ý giữ bản đến cuối rồi coi là chính xác. |
| Một xác nhận xảy ra đúng `started_at + 24 giờ` | Áp dụng v1 | Không tính vào tử số v1 vì cận phải mở; không đổi bộ lọc thành “nhỏ hơn hoặc bằng” để tăng tỷ lệ. |
| Nhật ký máy chủ còn một xác nhận hợp lệ chưa thấy trong tập sự kiện | Xin chốt báo cáo | Chưa chốt; điều tra phần thiếu hoặc khôi phục được kiểm chứng. Không thay xác nhận chưa nhận bằng một thất bại thật. |
| Xác nhận xảy ra sau bắt đầu 2 giờ nhưng tới hệ thống sau lần chốt cũ | Tính lại cohort D | Nếu hợp lệ, sửa kết quả v1 của D, ghi lịch sử lần sửa và thông báo phạm vi ảnh hưởng; không đưa vào cohort ngày nhận. |
| Cohort không có lượt bắt đầu hợp lệ | Công bố tỷ lệ | Hiện “không có dữ liệu” hoặc không xác định, kèm mẫu số 0; không hiện 0% như tỷ lệ thất bại quan sát được. |

### 6.3. Vì sao chọn thiết kế này?

1. **Tách hai mức chống trùng:** `event_id` giải quyết gửi lại; `checkout_id` giải quyết đơn vị cần đếm. Chỉ giữ 200 ID duy nhất vẫn dẫn tới 20%, nên thiếu tầng nghiệp vụ là sai quyết định.
2. **Đối soát bằng danh sách khóa và nguồn độc lập:** Hai tập có thể cùng 180 dòng nhưng lệch các lượt cụ thể. Nhật ký chuyển trạng thái cũng tránh bỏ mất xác nhận đã bị hủy sau đó khi chỉ nhìn trạng thái hiện tại.
3. **Tách phiên bản định nghĩa khỏi lần sửa kết quả:** Sửa thực thi từ 24% về 18% không đổi câu hỏi 24 giờ. Đổi sang 72 giờ ở mục 8 là đổi ý nghĩa và phải có v2 riêng.
4. **Có cổng chặn thay vì giấu lỗi:** Dữ liệu thiếu hoặc xung đột khiến bản chốt chưa đủ điều kiện, không phải lý do âm thầm bỏ bản ghi khó xử lý. Có thể tiếp tục phân tích phần độc lập đã xác minh, nhưng không dùng tổng bị ảnh hưởng để tuyên bố thành công.

## 7. Dữ liệu đến muộn và danh tính có thể làm sai phép so sánh

### 7.1. Phân biệt thời điểm xảy ra với thời điểm nhận

Sự kiện có thể đến muộn vì thiết bị mất mạng hoặc hệ thống xử lý chậm. Xếp theo ngày nhận sẽ dồn hành vi cũ vào ngày mới. Xếp theo thời điểm sự kiện phù hợp với nhiều câu hỏi hành vi, nhưng cần kiểm tra đồng hồ nguồn và cho phép cập nhật quá khứ.

Đối với chỉ số 24 giờ:

1. Đợi cửa sổ kết quả của từng lượt kết thúc.
2. Đợi thêm khoảng trễ được chọn dựa trên phân bố tiếp nhận thực tế.
3. Đối soát các nguồn trước khi chuyển từ tạm tính sang bản chốt.
4. Nếu dữ liệu đến sau bản chốt, sửa theo chính sách đã công bố và lưu lịch sử sửa.

Cần tách **cửa sổ hành vi** khỏi **thời gian chờ tiếp nhận**. Một xác nhận xảy ra sau 30 giờ không thuộc chỉ số 24 giờ dù nó đến rất nhanh. Một xác nhận xảy ra sau 2 giờ nhưng đến hệ thống sau 30 giờ vẫn có thể thuộc chỉ số 24 giờ khi dữ liệu được bổ sung.

Đọc thêm phân biệt thời gian sự kiện, thời gian xử lý và dữ liệu đến muộn trong [Apache Beam Programming Guide, mục Watermarks and late data](https://beam.apache.org/documentation/programming-guide/). Khi áp dụng vào báo cáo sản phẩm, chính sách chốt vẫn cần được thỏa thuận theo nguồn thực tế, không sao chép một giá trị mặc định của công cụ.

### 7.2. Không nhầm chống trùng với ghép danh tính

Nếu tính theo người dùng, một người dùng hai thiết bị có thể có hai ID ẩn danh trước khi đăng nhập. Quy tắc ghép danh tính có thể làm số người duy nhất trong quá khứ thay đổi. Đó là thay đổi mô hình danh tính, cần có phiên bản và khả năng tái lập.

Trong ví dụ ĐặtHẹn, mức hạt là `checkout_id`, nên không tự gộp hai lượt chỉ vì sau này phát hiện cùng một người. Nếu đổi sang “tỷ lệ người dùng hoàn tất”, cần định nghĩa lại cả tử số và mẫu số theo người, quy tắc ghép danh tính và cách xử lý người có nhiều lượt. Không đổi nhãn rồi tái sử dụng nguyên công thức cũ.

## 8. Quản lý thay đổi định nghĩa chỉ số

### 8.1. Phân loại thay đổi trước khi sửa dashboard

| Loại thay đổi | Ví dụ | Cách quản lý |
| --- | --- | --- |
| Sửa lỗi thực thi | Công thức yêu cầu đếm lượt nhưng truy vấn đếm dòng bị nhân. | Giữ ý nghĩa chỉ số, ghi phiên bản triển khai, tính lại phạm vi bị ảnh hưởng và thông báo kết quả sửa. |
| Đổi định nghĩa nghiệp vụ | Đổi cửa sổ hoàn tất từ 24 giờ sang 72 giờ. | Tạo phiên bản định nghĩa mới, chạy song song và đánh giá lại khả năng so sánh. |
| Đổi schema nhưng giữ ý nghĩa | Đổi cách mã hóa trạng thái, có ánh xạ tương đương đã kiểm tra. | Quản lý phiên bản schema và ánh xạ; xác nhận cùng ý nghĩa trước khi nối chuỗi thời gian. |
| Đổi cách nhận diện hoặc nguồn | Chuyển từ ID thiết bị sang tài khoản, hoặc từ client sang server. | Đánh giá tác động tới tập đối tượng; ghi phiên bản mô hình và nguồn, có thể cần phiên bản chỉ số mới. |
| Đổi phần trình bày | Đổi màu đường biểu đồ hoặc số chữ số thập phân. | Không đổi ý nghĩa, nhưng không dùng làm lý do che việc đổi bộ lọc hay đơn vị. |

Một quy tắc hữu ích: nếu cùng dữ liệu nghiệp vụ mà câu trả lời đúng theo quy tắc mới khác câu trả lời đúng theo quy tắc cũ, cần xem xét đó là thay đổi định nghĩa. Nếu câu trả lời cũ sai ngay theo hợp đồng cũ, đó là sửa lỗi. Không gọi mọi thay đổi là “sửa dữ liệu” để tránh công bố việc đổi ý nghĩa.

Tài liệu [dbt: Model versions](https://docs.getdbt.com/docs/mesh/govern/model-versions) mô tả cách giữ nhiều phiên bản mô hình và cho người dùng dữ liệu một giai đoạn chuyển đổi. Đó là cơ chế quản lý mô hình dữ liệu; PM vẫn phải ghi riêng ý nghĩa và phiên bản chỉ số, không mặc định phiên bản mô hình chính là phiên bản nghiệp vụ.

### 8.2. Nhật ký định nghĩa cần ghi gì?

Mỗi phiên bản cần có:

- Tên hiển thị, mã ổn định, đơn vị và câu hỏi sản phẩm.
- Chủ sở hữu định nghĩa và người chịu trách nhiệm thực thi.
- Tử số, mẫu số, mức hạt, điều kiện loại trừ và cách xử lý giá trị thiếu.
- Múi giờ, cửa sổ, quy tắc cohort, dữ liệu đến muộn và thời điểm chốt.
- Nguồn sự thật, khóa chống trùng và quy tắc ghép danh tính nếu có.
- Khác biệt với phiên bản trước và lý do đổi.
- Ngày áp dụng trong báo cáo, khoảng dữ liệu áp dụng và phạm vi tính lại lịch sử.
- Tác động dự kiến tới mục tiêu, cảnh báo, thử nghiệm và báo cáo liên quan.

Ngày áp dụng công thức và thời gian hành vi được tính là hai thông tin khác nhau. Hôm nay nhóm có thể áp dụng phiên bản mới rồi tính lại sáu tháng dữ liệu cũ. Nếu không lưu cả hai, người xem khó giải thích vì sao báo cáo của tháng trước vừa thay đổi.

### 8.3. Chạy song song trên cùng tập đối tượng

Tiếp tục tình huống 1.000 lượt: tại thời điểm cả cửa sổ 72 giờ lẫn dữ liệu đến muộn đã được quan sát đầy đủ, có 180 lượt xác nhận trong 24 giờ và **50 lượt khác** xác nhận từ mốc 24 giờ đến trước mốc 72 giờ. Tất cả đều là lượt duy nhất sau các phép kiểm tra.

| Phiên bản | Tử số | Mẫu số | Kết quả |
| --- | ---: | ---: | ---: |
| `booking_completion_24h_v1` | 180 | 1.000 | 18% |
| `booking_completion_72h_v2` | 230 | 1.000 | 23% |

Chênh lệch **5 điểm phần trăm** xuất hiện trên cùng hành vi, chỉ vì cửa sổ đo rộng hơn. Không thể tuyên bố quy trình đặt lịch cải thiện từ 18% lên 23% nhờ một tính năng mới dựa trên phép so sánh này.

Để đánh giá thay đổi sản phẩm theo thời gian, hãy so các cohort đã đủ độ chín bằng cùng một phiên bản. Để đánh giá tác động đổi định nghĩa, hãy so hai phiên bản trên cùng các cohort. Nếu cả sản phẩm lẫn định nghĩa cùng đổi, cần tách hai câu hỏi thay vì gán toàn bộ chênh lệch cho một nguyên nhân.

### 8.4. Khi nào tính lại lịch sử?

Chỉ tính lại khi dữ liệu cũ đủ trường và đủ ý nghĩa để áp dụng quy tắc mới. Việc tạo một truy vấn chạy được chưa chứng minh lịch sử có thể so sánh.

- Nếu có thể tính lại đáng tin cậy, công bố khoảng tính lại, phiên bản và kết quả đối chiếu với bản cũ.
- Nếu dữ liệu cũ thiếu sự kiện hoặc không phân biệt được trạng thái cần thiết, đánh dấu điểm đứt chuỗi, giữ chuỗi cũ và bắt đầu chuỗi mới.
- Nếu chỉ một phần lịch sử đủ điều kiện, giới hạn phạm vi so sánh ở phần đó.
- Không nhân toàn bộ lịch sử với một hệ số suy từ vài ngày chạy song song rồi trình bày như dữ liệu quan sát thật. Nếu dùng ước lượng, cần nhãn và giả định riêng.

Không nối 18% của định nghĩa 24 giờ ở tháng trước với 23% của định nghĩa 72 giờ ở tháng này thành một đường tăng liên tục mà không ghi chú. Mục tiêu và ngưỡng cảnh báo cũng cần được xem xét lại. Đổi định nghĩa để vượt mục tiêu cũ không tạo thêm giá trị cho người dùng.

## 9. Xử lý một sự cố dữ liệu ảnh hưởng quyết định sản phẩm

Giả sử dashboard tăng mạnh ngay sau một đợt ra mắt. Quy trình điều tra có thể như sau:

1. **Khoanh phạm vi:** chỉ số nào, cohort nào, nền tảng nào, từ phiên bản nào; có ảnh hưởng tử số, mẫu số hay cả hai không?
2. **Kiểm tra vận hành dữ liệu:** nguồn có ngừng gửi, trễ, đổi schema, đổi công thức hoặc chạy lại lịch sử không?
3. **So sánh các tầng:** khối lượng thô, số sự kiện duy nhất, số đơn vị nghiệp vụ duy nhất và số liệu đối soát. Lần theo một vài trường hợp cụ thể với quyền truy cập phù hợp.
4. **Xác định cơ chế lỗi:** mất sự kiện, gửi lại, phát hai ID, nhân dòng khi nối, sai cohort, sai thời gian hay đổi định nghĩa.
5. **Ước lượng tác động:** tính lại được phần nào; có thể xác định khoảng sai lệch không; phân khúc hoặc nhóm thử nghiệm nào chịu ảnh hưởng khác nhau?
6. **Bảo vệ quyết định:** đánh dấu con số tạm tính hoặc không dùng để kết luận; tạm dừng quyết định phụ thuộc trực tiếp vào phần hỏng. Tiếp tục dùng chỉ số hoặc phân khúc độc lập đã được kiểm tra nếu thích hợp.
7. **Sửa, tính lại và phòng ngừa:** xác minh nguyên nhân đã được xử lý, tái lập kết quả, cập nhật báo cáo và thêm kiểm tra cho cơ chế lỗi đó.

Không thay dữ liệu bị thiếu bằng 0 để dashboard trông đầy đủ. Cũng không mặc định bỏ toàn bộ ngày lỗi nếu việc bỏ ngày làm thiên lệch so sánh. Cần nêu rõ phần nào dùng được và phần nào chưa thể kết luận.

Với thử nghiệm A/B, kiểm tra lỗi theo từng nhóm. Nếu tính lại đầy đủ được, có thể phân tích lại sau khi xác nhận tính toàn vẹn. Nếu mất dữ liệu không thể khôi phục hoặc lỗi khác nhau giữa các nhóm, mức ý nghĩa thống kê không sửa được sai lệch đo lường. Có thể cần kéo dài hoặc chạy lại thử nghiệm với thiết kế phù hợp, thay vì công bố chiến thắng từ dữ liệu hỏng.

Một cập nhật nội bộ tốt có thể viết:

> Tỷ lệ hoàn tất 24 giờ của cohort D đang được rà soát vì xác nhận từ ứng dụng bị ghi lặp. Phần web đã đối soát xong và chưa thấy cùng lỗi. Chưa dùng số tổng để đánh giá đợt ra mắt. Nhóm dữ liệu đang tính lại theo khóa lượt đặt lịch; báo cáo sẽ ghi rõ phạm vi và thời điểm cập nhật.

Đây là mẫu giao tiếp cho tình huống giả định. Khi sử dụng thực tế, chỉ khẳng định phạm vi đã kiểm chứng, không tự hứa thời hạn chưa thống nhất.

## 10. Phân công và nhịp kiểm tra

PM không cần tự vận hành toàn bộ hệ thống dữ liệu, nhưng phải sở hữu ý nghĩa sản phẩm của con số và biết ai chịu trách nhiệm khi nó không đáng tin.

| Vai trò | Trách nhiệm trọng tâm |
| --- | --- |
| PM hoặc chủ sở hữu chỉ số | Xác định câu hỏi, mức hạt, điều kiện thành công, ngưỡng ảnh hưởng quyết định và chấp thuận thay đổi ý nghĩa. |
| Kỹ sư sản phẩm | Phát sự kiện đúng thời điểm, giữ ID qua lần gửi lại, bảo đảm quy tắc nghiệp vụ và cung cấp bối cảnh phiên bản phát hành. |
| Nhóm dữ liệu hoặc phân tích | Kiểm tra chất lượng, chống trùng, quản lý biến đổi, tính lại và cung cấp khả năng truy vết. |
| Chủ nguồn nghiệp vụ | Giải thích trạng thái, lịch sử thay đổi và nguồn đối soát có thẩm quyền. |
| Người dùng báo cáo | Đọc đúng phiên bản, độ chín và cảnh báo; phản hồi khi số liệu không phù hợp bối cảnh thực tế. |

Trong nhóm nhỏ, một người có thể kiêm nhiều vai trò, nhưng từng trách nhiệm vẫn phải có người nhận.

### Trước khi ra mắt tính năng

- Hợp đồng sự kiện và chỉ số đã được thống nhất chưa?
- Có kiểm tra hoàn tất, thất bại, hủy, mở lại, gửi lại, mất mạng và nhận muộn không?
- Cùng một hành động có thể được cả ứng dụng và máy chủ phát ra không? Nguồn nào được tính?
- Chạy lại đầu vào có làm tổng tăng thêm không?
- Số liệu từ các phiên bản cũ và mới có dùng cùng ý nghĩa không?
- Có đủ dữ liệu và quyền truy cập để đối soát mà không thu thập thừa thông tin cá nhân không?

### Sau khi ra mắt và trong vận hành

- Theo dõi độ phủ, dòng dư, xung đột khóa, độ trễ và khối lượng theo nguồn hoặc phiên bản liên quan.
- So sánh với nguồn độc lập, không chỉ so hai biểu đồ dùng cùng bảng dữ liệu lỗi.
- Gắn trạng thái dữ liệu như tạm tính, đã đối soát hoặc bị ảnh hưởng cùng khoảng thời gian cụ thể.
- Khi đổi định nghĩa, kiểm tra cả mục tiêu, tài liệu thử nghiệm và báo cáo mà người khác đang dùng.
- Khi đóng sự cố, ghi nguyên nhân, phạm vi sửa và kiểm tra phòng ngừa đã thêm.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng số dòng xác nhận làm tử số, dù có gửi lại | Lẫn bản tin vận chuyển với lượt hoàn tất; báo cáo phóng đại chuyển đổi | Sai: 240 dòng = 240 lượt. Đúng: chống trùng khóa sự kiện rồi khóa nghiệp vụ; đối chiếu 180 lượt với nguồn độc lập. |
| Gộp mọi sự kiện cùng người trong năm giây | Dùng gần nhau về thời gian để suy ra cùng hành động; xóa nhầm hai lượt hợp lệ | Dùng khóa lượt hoặc ID chuyển trạng thái; nếu thiếu khóa, công bố ước lượng tạm thời và kiểm tra nguy cơ gộp nhầm trên mẫu đối soát. |
| Giữ bản đến cuối khi cùng ID có nội dung khác nhau | Nhầm xung đột với retry; chọn nhầm đặt lịch và che lỗi phát ID | So sánh trường nghiệp vụ, cách ly cả nhóm xung đột; chỉ chọn bản theo cơ chế sửa có phiên bản đã được thỏa thuận. |
| Nối lượt với ba nhắc lịch rồi dùng `COUNT(*)` | Quan hệ một-nhiều làm nhân lượt; cả tỷ lệ lẫn doanh thu có thể sai | Tổng hợp bảng nhắc lịch về một hàng/lượt hoặc kiểm tra tồn tại; kiểm tra số khóa và tổng tiền trước/sau nối, không chỉ thêm `DISTINCT`. |
| Thấy không còn trùng thì công bố “dữ liệu đầy đủ” | Kiểm tra phần thừa không phát hiện phần thiếu; mất sự kiện ở một nền tảng có thể bị che trong tổng | Đối soát danh sách chuyển trạng thái và độ trễ theo nền tảng, phiên bản, nhóm thử nghiệm; chỉ chốt phạm vi đã đạt điều kiện. |
| Chuyển xác nhận đến muộn sang ngày nhận hoặc ghi 0% khi mẫu số rỗng | Lẫn thời gian tiếp nhận với hành vi, lẫn không có dữ liệu với thất bại; làm sai cohort | Gán theo `started_at` và cửa sổ `event_time`, có lịch sửa; với mẫu số 0 hiển thị không xác định, không tự điền 0. |
| Nối chuỗi 24 giờ với 72 giờ rồi ghi nhận tăng trưởng sản phẩm | Đổi định nghĩa nhưng giữ nhãn cũ; nhóm có thể ưu tiên sai hoặc nhận công cho tăng trưởng không có thật | Tạo v2, chạy song song trên cùng cohort đủ độ chín, ghi điểm đứt hoặc tính lại phần lịch sử đủ dữ kiện; đánh giá lại mục tiêu và cảnh báo. |

## Bài thực hành

Các bộ dữ liệu dưới đây là các ca giả định độc lập, không cộng dồn. Trừ khi đề nêu ngoại lệ, dùng hợp đồng v1 trong bài và coi dữ liệu đã đủ độ chín.

### Bài 1. Tính đúng các tầng và mẫu số

Một cohort có 800 lượt bắt đầu hợp lệ, đã chống trùng. Có 216 dòng xác nhận đúng phạm vi, còn 180 sự kiện logic và 160 lượt hoàn tất sau xử lý nghiệp vụ; không có xung đột hay dữ liệu thiếu.

**Đầu ra:** Lập bảng ba cách tính tỷ lệ hoàn tất; tính số dòng dư kỹ thuật, số dư nghiệp vụ, tỷ lệ dư ở mỗi tầng và tổng tỷ lệ dư. Viết một câu giải thích vì sao không cộng trực tiếp tỷ lệ của hai tầng.

### Bài 2. Cận thời gian và dữ liệu đến muộn

Cohort có đúng bốn lượt A, B, C, D đều bắt đầu lúc 09:00 ngày 10/06/2026 theo `Asia/Ho_Chi_Minh`. Nguồn nghiệp vụ xác minh thời điểm xác nhận: A lúc 10:00 cùng ngày; B lúc 08:59:59 ngày 11/06; C lúc 09:00 ngày 11/06; D không có xác nhận. B và C đã tới hệ thống trước 08:00 ngày 12/06, riêng A tới lúc 09:00 ngày 12/06; không có dữ liệu khác. Mọi thời điểm đều cùng múi giờ.

**Đầu ra:** Phân loại cả bốn lượt theo cửa sổ 24 giờ; tính tỷ lệ tại lần đối soát ngày 13/06. Nêu cách xử lý một báo cáo đã ghi nhầm “bản chốt” lúc 08:00 ngày 12/06 và chỉ tính được một lượt hoàn tất. Nêu thêm cách hiển thị nếu một cohort khác có mẫu số 0.

### Bài 3. Xung đột khóa trước khi nối dữ liệu

Mẫu số gồm ba lượt hợp lệ c1, c2, c3. Bảng xác nhận từ cùng một nguồn có các dòng dưới đây; mọi thời điểm hợp lệ. Các dòng e1 hoàn toàn giống nhau về nội dung nghiệp vụ.

| Dòng | event_id | checkout_id | booking_id |
| --- | --- | --- | --- |
| 1 | e1 | c1 | b1 |
| 2 | e1 | c1 | b1 |
| 3 | e2 | c1 | b1 |
| 4 | e3 | c2 | b2 |
| 5 | e3 | c2 | b9 |
| 6 | e4 | c3 | b3 |

Một bảng nhắc lịch có ba dòng cho c1, hai dòng cho c3. Chưa có cơ chế cho phép sửa nội dung sự kiện e3; việc c2 đã xác nhận cho đặt lịch nào vẫn đang điều tra.

**Đầu ra:** Ghi quyết định cho từng nhóm e1, e2/c1, e3 và e4; xác định số lượt có thể xác nhận từ phần không xung đột. Giải thích vì sao phép nối với nhắc lịch có thể biến hai lượt thành năm dòng, cách tránh lỗi và vì sao chưa được công bố tỷ lệ cuối cùng cho cả cohort.

### Bài 4. Độ phủ tổng che mất phân khúc

Nhật ký máy chủ liệt kê 100 xác nhận kỳ vọng từ Android và 100 từ web. Sự kiện đã chuẩn hóa khớp được 80 khóa Android, 100 khóa web; không có khóa thừa hay trùng. Tất cả đã qua thời gian chờ. Với quyết định ra mắt đang xét, nhóm đã quy định phải đối soát đủ 100% tập khóa kỳ vọng trước khi chốt.

**Đầu ra:** Tính độ phủ tổng và từng nền tảng. Đề xuất ba việc điều tra hoặc khôi phục, quyết định có cho phép dùng số tổng để kết luận đợt ra mắt không, và viết cập nhật nội bộ hai câu chỉ nêu điều đã biết. Đây là ngưỡng riêng của ca, không phải chuẩn ngành.

### Bài 5. Thiết kế chuyển phiên bản mà không tạo tăng trưởng giả

Một nhóm muốn đổi từ hoàn tất 24 giờ sang 48 giờ. Trên cùng cohort 600 lượt bắt đầu hợp lệ đã đủ thời gian quan sát, có 90 lượt hoàn tất trong 24 giờ và 30 lượt khác hoàn tất từ mốc 24 giờ đến trước 48 giờ. Dữ liệu tháng 1 thiếu thời điểm xác nhận nên không thể tái dựng cửa sổ; tháng 2 có đủ trường và đã kiểm tra. Mục tiêu đang dùng là 18% theo định nghĩa 24 giờ.

**Đầu ra:** Lập phiếu chuyển đổi gồm mã hai phiên bản và kết quả chạy song song; cách trình bày lịch sử; người duyệt, người thực thi, thứ tự chuyển báo cáo và cách xử lý mục tiêu 18%. Viết ít nhất bốn tiêu chí nghiệm thu Given–When–Then, có nhánh không thể tính lại tháng 1.

## Câu hỏi tự kiểm tra

1. Vì sao `unique` và `not_null` cùng đạt vẫn chưa chứng minh mọi xác nhận nghiệp vụ đều đã được ghi nhận?
2. Một người có hai `checkout_id` khác nhau, đều hoàn tất hợp lệ. Chỉ số của bài đếm mấy lượt? Nếu chuyển sang đo theo người thì phải định nghĩa lại điều gì?
3. Hai bản ghi có cùng `event_id` nhưng khác `booking_id` có nên giữ bản đến cuối không? Cần kiểm tra điều gì trước?
4. Trong ca ĐặtHẹn, v1 là 18%, v2 cửa sổ 72 giờ là 23%. Vì sao phát biểu “tính năng mới giúp tăng 5 điểm phần trăm” chưa có cơ sở?
5. Dashboard hết trùng nhưng nguồn nghiệp vụ còn xác nhận chưa có sự kiện. Có thể gọi tỷ lệ hiện tại là bản chốt đáng tin không, và điều này ảnh hưởng quyết định A/B thế nào?
6. Vì sao không dùng `schema_version` thay thế `metric_definition_version`? Đổi màu biểu đồ và đổi cửa sổ đo có giống nhau về quản lý phiên bản không?

## Đáp án gợi ý

<details>
<summary>Đáp án 5 bài thực hành</summary>

### Bài 1

| Cách tính | Phép tính | Kết quả |
| --- | --- | ---: |
| Đếm dòng thô | 216/800 | 27% |
| Chỉ chống trùng sự kiện | 180/800 | 22,5% |
| Đếm đúng lượt | 160/800 | 20% |

Dư kỹ thuật là `216 − 180 = 36` dòng, chiếm `36/216 ≈ 16,67%`. Dư nghiệp vụ là `180 − 160 = 20` ở tầng sau, chiếm `20/180 ≈ 11,11%`. Tổng dư là `56/216 ≈ 25,93%`. Không cộng 16,67% với 11,11% vì mẫu số khác nhau; các lượng dư 36 và 20 có thể cộng trong ca tuần tự không chồng lấn này.

### Bài 2

A trong cửa sổ vì xác nhận sau 1 giờ; B trong cửa sổ vì còn trước cận phải 1 giây; C đúng cận 24 giờ nên không tính; D không hoàn tất. Kết quả đã đối soát là `2/4 = 50%`. Việc A đến muộn không đổi thời điểm hành vi và không biến nó thành lượt của ngày 12/06.

Báo cáo cũ `1/4 = 25%` phải được ghi nhận là chốt sai khi chưa đối soát đầy đủ: tính lại cohort 10/06 bằng v1, công bố sửa từ 25% lên 50% do dữ liệu đến muộn, lưu lần sửa và rà lại quyết định đã dùng bản cũ. Không ghi là cải thiện sản phẩm. Cohort mẫu số 0 hiển thị không xác định hoặc không có dữ liệu, vì chưa có lượt nào để ước lượng tỷ lệ.

### Bài 3

- e1: hai bản tương đương, giữ một sự kiện và ghi một dòng dư kỹ thuật.
- e2/c1: ID khác nhưng cùng lần hoàn tất của c1, nên tầng nghiệp vụ chỉ đếm c1 một lần.
- e3: hai nội dung xung đột, cách ly cả nhóm để điều tra; không có căn cứ chọn b2 hoặc b9 từ thứ tự nhận.
- e4: một sự kiện hợp lệ cho c3, giữ lại.

Phần không xung đột xác nhận được hai lượt c1 và c3. Nối trực tiếp với nhắc lịch tạo `3 + 2 = 5` dòng, không phải năm lượt; tổng hợp nhắc lịch về một dòng mỗi lượt hoặc dùng kiểm tra tồn tại trước khi tính. c2 chưa rõ nên không được lặng lẽ xóa khỏi mẫu số 3, cũng không coi là thất bại đã biết. Có thể nêu “đã xác nhận 2/3, còn 1 lượt đang điều tra”, nhưng chưa công bố tỷ lệ cuối cùng của toàn cohort.

### Bài 4

Độ phủ tổng là `180/200 = 90%`, Android `80/100 = 80%`, web `100/100 = 100%`. Không đạt điều kiện chốt đã thống nhất vì còn 20 khóa Android chưa khớp. Không dùng tổng này để kết luận ra mắt; phần web chỉ có thể dùng riêng nếu kiểm tra tính hợp lệ và các điều kiện khác của nó cũng đạt.

Ba việc phù hợp: đối chiếu danh sách 20 khóa với nhật ký phát và tiếp nhận để phân biệt chưa phát, mất hoặc ánh xạ sai; phân rã theo phiên bản ứng dụng và nhóm thử nghiệm; khôi phục hoặc phát lại có kiểm soát rồi đối soát lại, kiểm tra chạy lại không tăng trùng.

Mẫu cập nhật: “Đối soát hiện khớp 80/100 xác nhận Android và 100/100 xác nhận web trong phạm vi kiểm tra; chưa xác định nguyên nhân 20 khóa chưa khớp. Chưa dùng số tổng để kết luận đợt ra mắt; cần làm rõ và xử lý phần thiếu trước khi chốt.” Không tự đưa ngày hẹn hoàn tất hoặc khẳng định toàn bộ web đáng tin từ một phép kiểm tra duy nhất.

### Bài 5

Phiếu chuyển đổi có thể ghi:

| Hạng mục | Phương án |
| --- | --- |
| v1 | `booking_completion_24h_v1`: `90/600 = 15%`. |
| v2 | `booking_completion_48h_v2`: `(90 + 30)/600 = 20%`. |
| Ý nghĩa chênh lệch | 5 điểm phần trăm do cửa sổ trên cùng cohort, chưa chứng minh tác động sản phẩm. |
| Lịch sử | Giữ v1 tháng 1 nếu có kết quả cũ đáng tin; không dựng v2 tháng 1 từ dữ kiện thiếu. Tháng 2 tính lại được sau kiểm tra; v2 có điểm bắt đầu riêng và ghi rõ phạm vi. |
| Trách nhiệm, thứ tự | PM duyệt ý nghĩa; nhóm dữ liệu triển khai và đối chiếu; chủ báo cáo kiểm tra nơi sử dụng. Chạy song song → nghiệm thu → thông báo → chuyển báo cáo đã được duyệt → ngừng bản cũ sau khi kiểm tra người dùng phụ thuộc. |
| Mục tiêu | 18% v1 chưa đạt vì v1 mới là 15%. Giữ mục tiêu với v1 hoặc thống nhất mục tiêu v2 mới dựa trên đường cơ sở phù hợp; không lấy 20% v2 để báo đã vượt mục tiêu v1. |

Năm tiêu chí Given–When–Then mẫu:

1. Given cùng cohort 600 lượt đủ độ chín, When chạy hai định nghĩa, Then v1 ra 15% và v2 ra 20%, hiển thị đúng mã và cửa sổ.
2. Given một xác nhận đúng mốc 48 giờ, When chạy v2, Then không tính vào tử số vì vẫn dùng cận phải mở.
3. Given tháng 1 thiếu thời điểm xác nhận, When yêu cầu v2 lịch sử, Then đánh dấu không tái dựng được, không điền bằng tỷ lệ hoặc hệ số suy từ tháng 2.
4. Given tháng 2 đủ trường, When tính lại, Then lưu phiên bản, phạm vi, thời điểm chạy và đối chiếu cùng cohort; chạy lại cùng đầu vào không đổi kết quả.
5. Given báo cáo đang dùng mục tiêu 18% của v1, When chuyển v2, Then chưa tuyên bố đạt mục tiêu trước khi PM duyệt mục tiêu phù hợp và chủ báo cáo cập nhật nhãn, chú giải cùng cảnh báo.

</details>

<details>
<summary>Đáp án 6 câu hỏi tự kiểm tra</summary>

1. Hai kiểm tra chỉ xét các bản ghi đã có. Một sự kiện chưa bao giờ đến hệ thống không thể vi phạm tính duy nhất hay trường bắt buộc trong tập đã nhận; cần nguồn đối soát độc lập để tìm phần thiếu.
2. Đếm hai lượt vì mức hạt là `checkout_id`. Đo theo người cần mô hình danh tính, quy tắc nhiều lượt/người và tử số, mẫu số cùng mức người; không chỉ đổi nhãn dashboard.
3. Không. Cần xác minh phạm vi ID, nội dung nghiệp vụ, nguồn phát và cơ chế sửa có phiên bản. Nếu chưa có quy tắc hợp lệ cho khác biệt đó, cách ly nhóm xung đột thay vì tùy ý giữ bản cuối.
4. Cùng dữ liệu cho `180/1.000 = 18%` ở cửa sổ 24 giờ và `230/1.000 = 23%` ở cửa sổ 72 giờ, chênh 5 điểm phần trăm chỉ vì thay cửa sổ. Muốn đánh giá tính năng cần cùng định nghĩa trên các cohort phù hợp hoặc một thử nghiệm có dữ liệu đáng tin.
5. Không, vì hết ghi thừa không có nghĩa hết ghi thiếu. Với A/B phải kiểm tra thiếu theo từng nhóm; thiếu khác nhau có thể làm lệch kết quả, và ý nghĩa thống kê không sửa được lỗi đo lường đó. Khôi phục, phân tích lại hoặc thiết kế kiểm tra lại theo phạm vi ảnh hưởng.
6. Schema mô tả bản tin, còn phiên bản chỉ số mô tả câu hỏi và cách tính. Cùng schema vẫn có thể tính cửa sổ 24 giờ hoặc 72 giờ. Đổi màu không đổi ý nghĩa, còn đổi cửa sổ cần quản lý như thay đổi định nghĩa và đánh giá khả năng so sánh.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ câu hỏi sản phẩm, mã định nghĩa và người chịu trách nhiệm duyệt ý nghĩa.
- [ ] Mức hạt của tử số và mẫu số khớp; tử số chỉ chứa khóa thuộc cohort mẫu số.
- [ ] Hợp đồng có múi giờ, cận thời gian, loại trừ và cách hiển thị mẫu số 0.
- [ ] Khóa kỹ thuật ghi rõ phạm vi theo nguồn hoặc tổ chức; retry giữ ID và nội dung nghiệp vụ tương đương.
- [ ] Có quy tắc chống trùng nghiệp vụ không xóa nhầm hai lượt hợp lệ; mọi nhóm xung đột có cách ly và trạng thái điều tra.
- [ ] Kiểm tra trước/sau nối xác nhận số đơn vị và tổng giá trị không bị nhân bởi quan hệ một-nhiều.
- [ ] Đối soát danh sách khóa với nguồn độc lập đúng trạng thái và thời gian, không chỉ so tổng.
- [ ] Kiểm tra độ phủ và độ trễ theo nền tảng, phiên bản và nhóm thử nghiệm liên quan; phần thiếu không bị tự đổi thành 0.
- [ ] Nhãn tạm tính/bản chốt có điều kiện cụ thể; dữ liệu đến muộn có quy trình sửa và lịch sử thay đổi.
- [ ] Chạy lại cùng đầu vào tái lập cùng kết quả; lưu phiên bản thực thi, tập đầu vào và lý do loại dòng theo quyền truy cập, thời hạn lưu giữ đã thống nhất.
- [ ] Khi đổi định nghĩa, có chạy song song cùng cohort đủ độ chín, giới hạn tính lại lịch sử, điểm đứt chuỗi và cập nhật mục tiêu/cảnh báo.
- [ ] Kết luận phân biệt sửa số liệu với tác động sản phẩm; dữ liệu và nhật ký kiểm tra không chứa thông tin cá nhân vượt nhu cầu được phép.

## Kết luận

Chỉ số đáng tin cần một định nghĩa rõ, một đường đi dữ liệu có kiểm tra và khả năng tái lập kết quả. Hãy chống trùng theo đúng mức hạt, theo dõi cả phần thiếu lẫn phần thừa, và coi mỗi thay đổi định nghĩa là một thay đổi cần quản lý. Khi các điều kiện đó chưa đạt, điều hữu ích nhất cho quyết định sản phẩm là nói rõ giới hạn của con số, thay vì đưa ra một kết luận chắc chắn hơn dữ liệu cho phép.

## Tài liệu tham khảo

1. [dbt Developer Hub — Add data tests to your DAG](https://docs.getdbt.com/docs/build/data-tests).
   Tra cứu các phép kiểm tra tính duy nhất, trường không rỗng, giá trị cho phép và quan hệ tham chiếu; dùng để chuyển hợp đồng đo lường thành điều kiện kiểm tra cụ thể.
2. [Apache Beam — Programming Guide](https://beam.apache.org/documentation/programming-guide/).
   Tra cứu mục “Watermarks and late data” và “Triggers” để phân biệt thời gian sự kiện với thời gian xử lý, cách tiếp nhận dữ liệu đến muộn và công bố kết quả theo cửa sổ.
3. [dbt Developer Hub — Model versions](https://docs.getdbt.com/docs/mesh/govern/model-versions).
   Tra cứu cách duy trì nhiều phiên bản mô hình, thay đổi có thể phá tương thích và giai đoạn chuyển đổi cho người dùng dữ liệu; đối chiếu với nhu cầu quản lý phiên bản định nghĩa chỉ số.
