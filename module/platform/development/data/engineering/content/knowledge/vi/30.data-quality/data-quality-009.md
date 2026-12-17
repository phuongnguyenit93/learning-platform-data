# Thiết lập mức nghiêm trọng, ngưỡng và trách nhiệm xử lý cảnh báo

Một phép kiểm tra tìm được 12 đơn hàng thiếu tham chiếu khách hàng chưa cho biết phải đánh thức người trực, chặn bản dữ liệu hay chỉ tạo việc cần xử lý. Quyết định còn phụ thuộc tổng số đơn đủ điều kiện, người sử dụng dữ liệu, thời điểm họ cần dữ liệu, khả năng khắc phục và người có quyền cho phép công bố. Nếu gộp tất cả thành một nhãn “lỗi”, đội vận hành dễ nhận quá nhiều thông báo nhưng vẫn bỏ sót vấn đề quan trọng.

Bài học này hướng dẫn biến kết quả kiểm tra thành một chính sách có thể giải thích và kiểm chứng: đo điều gì, ngưỡng nào áp dụng, ảnh hưởng ở mức nào, bản dữ liệu được xử lý ra sao và ai phải hành động. Bạn sẽ xây dựng một tình huống học tập xuyên suốt, đọc cấu hình dbt đúng đơn vị, theo dõi vòng đời sự cố và luyện cách xử lý những trường hợp như mẫu nhỏ, phép kiểm tra không chạy hoặc cảnh báo đã bị tắt tiếng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt kết quả đo, mức nghiêm trọng, quyết định công bố và quyết định gửi thông báo.
- Định nghĩa ngưỡng bằng số lượng, tỷ lệ, tập đủ điều kiện, đơn vị và toán tử so sánh rõ ràng.
- Thiết kế cơ chế duy trì vi phạm, chống dao động, gom nhóm và chống gửi trùng.
- Gán trách nhiệm tiếp nhận, chẩn đoán, sửa dữ liệu, xác minh và quyết định công bố.
- Phân biệt trạng thái chất lượng dữ liệu với trạng thái hoạt động của hệ thống kiểm tra.
- Đọc đúng `severity`, `error_if`, `warn_if` và `fail_calc` trong dbt.
- Viết thông tin cảnh báo đủ để xử lý mà không đưa dữ liệu nhạy cảm vào thông báo rộng.

## 1. Bốn quyết định phải tách riêng

Hãy xem một snapshot dữ liệu là một phiên bản đầu vào đã xác định. Kết quả kiểm tra snapshot đó đi qua bốn lớp.

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Đo lường | Phát hiện gì trên tập nào? | 12/1.000 đơn đủ điều kiện thiếu tham chiếu |
| Chính sách mức độ | Vi phạm ảnh hưởng ở mức nào theo chính sách? | ERROR |
| Cổng công bố | Snapshot này có được đưa cho người dùng không? | HOLD |
| Vòng đời và thông báo | Có mở sự cố, gửi thông báo hoặc chuyển cấp không? | Mở sự cố ngay, giao người trực tiếp nhận |

Một kết quả đo có thể được lưu lại dù chưa đủ điều kiện gửi thông báo. Một sự cố có thể vẫn mở trong khi snapshot mới đã dưới ngưỡng chặn. Tắt tiếng thông báo cũng không làm snapshot vượt qua cổng công bố.

Mức nghiêm trọng và độ khẩn cấp có liên quan nhưng không đồng nhất. Dữ liệu lịch sử bị sai lớn có thể rất nghiêm trọng, song thời điểm xử lý phải dựa trên lịch sử dụng thực tế. Một sai lệch nhỏ trước giờ công bố báo cáo có thể cần hành động sớm hơn. Chính sách nên ghi cả ảnh hưởng dự kiến lẫn thời gian cần phản ứng, thay vì dùng một nhãn để biểu đạt mọi thứ.

Tên gọi như INFO, WARN, ERROR, CRITICAL không có ý nghĩa thống nhất ở mọi tổ chức. Bài này sử dụng chúng như **quy ước học tập**, không phải chuẩn bắt buộc hay quy trình đã được phê duyệt cho một hệ thống thực tế.

## 2. Xác định ảnh hưởng trước khi đặt ngưỡng

Đừng chọn “1%” chỉ vì con số dễ nhớ. Trước tiên, hãy mô tả dữ liệu phục vụ ai và sai lệch làm hỏng quyết định nào.

Những yếu tố cần xem xét gồm:

- **Mục đích sử dụng:** trường dữ liệu chỉ để phân nhóm nội bộ hay quyết định quyền truy cập, số tiền hoặc trạng thái giao dịch?
- **Phạm vi lan truyền:** một phân vùng, một khách hàng, toàn bộ báo cáo hay nhiều sản phẩm dữ liệu?
- **Khả năng khắc phục:** có thể tính lại từ nguồn đáng tin cậy hay phải thu thập lại dữ liệu?
- **Độ nhạy theo thời gian:** người dùng sẽ đọc bản dữ liệu sau năm phút hay sau một tuần?
- **Cách sử dụng thực tế:** có sản phẩm phía sau đang đọc trực tiếp hay bản dữ liệu còn ở vùng chuẩn bị?
- **Tính chất trường dữ liệu:** mất khóa nối có thể làm rơi bản ghi trong phép kết hợp; mất mô tả tùy chọn có thể chỉ giảm mức đầy đủ.

Ví dụ, cùng 20 giá trị trống có thể là chuyện nhỏ trong trường ghi chú, nhưng làm mất đối soát nếu nằm ở khóa giao dịch bắt buộc. Số lượng cần được đặt trong ngữ cảnh của hợp đồng dữ liệu.

Một bảng mô tả ảnh hưởng nên chỉ ra cả điều còn chưa biết. “Có thể ảnh hưởng báo cáo doanh thu của phân vùng ngày X; chưa xác định người dùng đã tải dữ liệu hay chưa” hữu ích hơn khẳng định “toàn bộ doanh thu sai” khi chưa có bằng chứng.

### 2.1. Định nghĩa mức độ theo hành động

Một khung học tập có thể như sau:

| Mức | Diễn giải trong tình huống học tập | Hành động điển hình |
|---|---|---|
| INFO | Có sai lệch dưới ngưỡng can thiệp; hoặc tập nhỏ cần theo dõi | Lưu bằng chứng, theo dõi xu hướng |
| WARN | Cần kiểm tra; chưa vượt ngưỡng chặn được quy định | Tạo việc xử lý khi vi phạm duy trì |
| ERROR | Vi phạm đủ lớn để giữ bản dữ liệu ứng viên | Tiếp nhận ngay, tìm nguyên nhân và sửa |
| CRITICAL | Phạm vi hoặc mức độ vượt ngưỡng nghiêm trọng nhất của tình huống | Chuyển cấp ngay theo tuyến đã định |

“Điển hình” không thay thế chính sách cụ thể. Một hệ thống thực tế có thể chặn ngay khi khóa chính trùng một lần, hoặc chỉ cảnh báo với một chỉ số tham khảo dù tỷ lệ sai lớn. Điều đó cần được ghi thành quy tắc theo sản phẩm và người sử dụng.

## 3. Hợp đồng của một phép đo

Một tên quy tắc chưa đủ để đặt ngưỡng. Định nghĩa phép đo phải có các thành phần sau:

| Thành phần | Nội dung cần rõ |
|---|---|
| Phạm vi | Môi trường, sản phẩm, bảng, phân vùng, snapshot |
| Tập đủ điều kiện | Bản ghi nào phải tuân thủ quy tắc |
| Tử số | Đếm bản ghi, khóa phân biệt, nhóm trùng hay số tiền |
| Mẫu số | Tổng số phần tử đủ điều kiện cùng phạm vi |
| Đơn vị | Bản ghi, tỷ lệ 0–1, phần trăm 0–100, phút, đồng tiền cụ thể |
| Thời điểm | Dữ liệu được chụp khi nào, phép kiểm tra hoàn tất khi nào |
| Phiên bản | Phiên bản quy tắc, chính sách ngưỡng và mã thực thi |
| Trạng thái thực thi | Đã đánh giá đầy đủ hay chưa thể đánh giá |
| Bằng chứng | Tham chiếu báo cáo có quyền truy cập phù hợp |

Nếu tử số tính trên snapshot hôm nay nhưng mẫu số lấy từ hôm qua, tỷ lệ không còn mô tả một quần thể thống nhất. Nếu chỉ lấy 100 dòng mẫu thì không được gọi số vi phạm trong mẫu là số vi phạm của toàn bộ bảng.

### 3.1. Số lượng và tỷ lệ trả lời hai câu hỏi khác nhau

Giả sử `m` là số vi phạm và `n` là số bản ghi đủ điều kiện.

- Số lượng `m` cho biết quy mô tuyệt đối của việc cần xử lý.
- Tỷ lệ `m / n` cho biết mức độ phổ biến trong tập được kiểm tra.

Một bản ghi lỗi trên 20 bản ghi là 5%; một bản ghi lỗi trên 1.000.000 bản ghi là 0,0001%. Ngược lại, tỷ lệ nhỏ trên một tập rất lớn vẫn có thể tương ứng với hàng nghìn bản ghi.

Kết hợp hai điều kiện có thể phù hợp hơn một điều kiện đơn lẻ, nhưng phải ghi rõ toán tử. “Số lượng lớn **hoặc** tỷ lệ cao” khác “số lượng lớn **và** tỷ lệ cao”. Chính sách thay đổi nếu chỉ sửa một từ này.

### 3.2. Tập nhỏ và mẫu số bằng không

Ngưỡng tỷ lệ trên tập rất nhỏ thường biến động mạnh. Một chính sách có thể chỉ bật nhánh tỷ lệ khi đủ số quan sát, đồng thời giữ nhánh số lượng để không bỏ qua quy mô sai lệch rõ rệt. Đây là lựa chọn chính sách, không phải chứng minh thống kê rằng tỷ lệ đã đủ tin cậy.

Khi `n = 0`:

- Không chia cho không.
- Không tự biến kết quả thành 0% rồi kết luận chất lượng tốt.
- Không biến kết quả thành 100% nếu không có định nghĩa phù hợp.
- Xác định tập rỗng có được phép trong hợp đồng hay không.

Một bảng sự kiện không có sự kiện trong một khoảng thời gian có thể hợp lệ. Một snapshot đơn hàng bắt buộc có dữ liệu mà lại rỗng cần được giữ lại để điều tra. Hai tình huống có cùng `n = 0` nhưng khác hợp đồng.

### 3.3. Ranh giới và đơn vị

Các điều kiện sau khác nhau:

```text
m > 10
m >= 10
m / n >= 0.01       # tỷ lệ từ 0 đến 1
100 * m / n >= 1    # phần trăm từ 0 đến 100
```

Bài này dùng ngưỡng bao gồm ranh giới: `>=`. Với tỷ lệ, các ví dụ Python dùng phép nhân chéo số nguyên để tránh việc chuyển đổi số thực làm mờ ranh giới.

Với tiền, ngoài đơn vị còn phải có đồng tiền, cách quy đổi và thời điểm tỷ giá. Không cộng các giá trị khác đồng tiền rồi so với một ngưỡng tiền chung. Với độ trễ, cần ghi rõ so thời điểm sự kiện, thời điểm thu thập hay thời điểm xử lý. Tên chỉ số không tự bảo đảm các đơn vị đó.

## 4. Tình huống học tập: đơn hàng thiếu tham chiếu khách hàng

**Toàn bộ dữ liệu, ngưỡng, vai trò, mốc giờ và mục tiêu phản ứng dưới đây là giả lập để học. Chúng không đại diện cho một doanh nghiệp hoặc phê duyệt vận hành thực tế.**

Một pipeline tạo các snapshot đơn hàng ứng viên. Trước khi công bố, hệ thống kiểm tra các đơn đủ điều kiện phải có `customer_reference` khác NULL.

Hợp đồng của fixture:

- `n`: số đơn có `is_eligible = true` trong một snapshot.
- `m`: số đơn thuộc tập đó có `customer_reference IS NULL`.
- Mỗi đơn xuất hiện một lần trong snapshot; kiểm tra trùng khóa là một quy tắc riêng bắt buộc trong hệ thống đầy đủ.
- Chuỗi rỗng chưa được coi là NULL trong quy tắc này. Nếu muốn bắt cả chuỗi rỗng, phải thay đổi định nghĩa và phiên bản quy tắc.
- Snapshot đã hoàn tất và bất biến; không kiểm tra một bảng đang bị ghi dở.
- Mỗi lần quan sát tham chiếu đúng snapshot và cùng phiên bản chính sách.
- Snapshot được kỳ vọng có ít nhất một đơn đủ điều kiện. `n = 0` là trạng thái EMPTY cần giữ lại.
- `m` và `n` phải là số nguyên, `0 <= m <= n`.
- Không có kết quả đáng tin cậy khi truy vấn thất bại, nguồn không đọc được hoặc thiếu kiểm tra bắt buộc. Khi đó dùng UNKNOWN.
- Các bản ghi giả lập chỉ dùng số lượng và mã kỹ thuật; không chứa thông tin nhận diện khách hàng.

Để tập trung vào một quy tắc, cổng công bố trong các ví dụ giả định các kiểm tra bắt buộc khác đã hoàn tất và đạt yêu cầu. Trong hệ thống đầy đủ, chỉ được cho qua khi **mọi** điều kiện bắt buộc đã có kết quả hợp lệ.

### 4.1. Chính sách mức độ tức thời

Đánh giá theo thứ tự từ trên xuống; dừng ở điều kiện đầu tiên đúng:

| Thứ tự | Mức quan sát | Điều kiện |
|---|---|---|
| 1 | CRITICAL | `m >= 50` **hoặc** `n >= 100` và tỷ lệ `>= 5%` |
| 2 | ERROR | `m >= 10` **hoặc** `n >= 100` và tỷ lệ `>= 1%` |
| 3 | WARN | `m >= 3` **hoặc** `n >= 100` và tỷ lệ `>= 0,5%` |
| 4 | INFO | `n < 100` và `m > 0`, chưa khớp các mức trên |
| 5 | CLEAR | Các trường hợp đã đánh giá còn lại |

UNKNOWN và EMPTY là trạng thái đánh giá, không phải mức độ lỗi dữ liệu. CLEAR nghĩa là “dưới ngưỡng can thiệp của chính sách”, không có nghĩa là “không có bản ghi vi phạm”.

Ví dụ, `n = 1.000, m = 2` được phân loại CLEAR dù vẫn phải lưu hai vi phạm. `n = 20, m = 1` được INFO vì nhánh tỷ lệ chưa bật. Không được diễn giải INFO là “tỷ lệ chắc chắn an toàn”.

### 4.2. Cổng công bố của fixture

Cổng xét **snapshot ứng viên hiện tại**, không xét mức cao nhất của sự cố trong quá khứ:

| Trạng thái hiện tại | Quyết định |
|---|---|
| ERROR hoặc CRITICAL | HOLD |
| UNKNOWN hoặc EMPTY | HOLD |
| WARN hoặc INFO | ALLOW_WITH_NOTICE |
| CLEAR | ALLOW |

ALLOW_WITH_NOTICE nghĩa là được công bố theo quy tắc học tập và lưu thông tin sai lệch; không nhất thiết gửi tin nhắn cho một người ngay lúc đó.

Quyết định được gắn với `snapshot_id`. Snapshot lúc 09:30 được ALLOW không làm snapshot lỗi lúc 09:20 tự được phát hành. Nếu sản phẩm cần giữ toàn bộ luồng cho đến khi sự cố đóng, phải thêm một chính sách giữ và mở khóa riêng. Fixture này không áp dụng cơ chế đó.

### 4.3. Chính sách vòng đời và thông báo

Trong cùng môi trường, sản phẩm, quy tắc và phiên bản:

1. WARN phải xuất hiện trong **hai quan sát hợp lệ liên tiếp trên hai snapshot khác nhau** mới mở sự cố.
2. ERROR hoặc CRITICAL mở sự cố ngay.
3. Nếu sự cố đang mở và mức quan sát cao hơn mức cao nhất đã ghi nhận, chuyển cấp ngay.
4. Quan sát lặp ở cùng mức được lưu, không gửi lại thông báo mở sự cố ở mỗi snapshot.
5. Chỉ đóng sự cố sau hai quan sát hợp lệ liên tiếp đáp ứng đồng thời:
   - `n >= 100`;
   - `m <= 1`;
   - tỷ lệ `<= 0,1%`.
6. UNKNOWN, EMPTY hoặc quan sát không đạt điều kiện phục hồi đặt chuỗi xác nhận phục hồi về 0.
7. UNKNOWN hoặc EMPTY mở một vấn đề về khả năng đánh giá/đầu vào riêng; chúng không tự nâng mức lỗi dữ liệu lên CRITICAL.
8. Khi phép đánh giá hoạt động trở lại, vấn đề đầu vào có thể kết thúc; sự cố chất lượng dữ liệu chỉ đóng khi đủ bằng chứng phục hồi.
9. Không tự hạ mức cao nhất của một sự cố đang mở. Lưu riêng mức quan sát hiện tại và mức cao nhất để người đọc không nhầm.

Điều kiện phục hồi chặt hơn điều kiện mở cảnh báo tạo ra một vùng chống dao động, thường gọi là **hysteresis**. `m = 2` trên 1.000 đơn dưới ngưỡng WARN nhưng chưa được tính là một lần xác nhận phục hồi.

Các snapshot có thể chứa nhiều đơn giống nhau. Không cộng `m` của các snapshot chồng lặp rồi gọi tổng đó là số đơn lỗi phân biệt. Chuỗi quan sát ở đây xác nhận tình trạng duy trì qua các lần kiểm tra, không tạo ra các mẫu thống kê độc lập.


## 5. Đọc một chuỗi quan sát từ đầu đến cuối

Các mốc giờ sau thuộc cùng một ngày giả lập. Mỗi dòng là một snapshot mới, cùng phạm vi và cùng phiên bản chính sách.

| Thời điểm | n | m | Kết quả hiện tại | Cổng | Diễn biến sự cố dữ liệu |
|---|---:|---:|---|---|---|
| 09:00 | 1.000 | 0 | CLEAR | ALLOW | Chưa có sự cố |
| 09:05 | 1.000 | 3 | WARN | ALLOW_WITH_NOTICE | Vi phạm WARN lần 1, chưa mở |
| 09:10 | 1.000 | 4 | WARN | ALLOW_WITH_NOTICE | WARN lần 2, mở sự cố |
| 09:15 | 1.000 | 12 | ERROR | HOLD | Chuyển cấp lên ERROR |
| 09:20 | 1.000 | 55 | CRITICAL | HOLD | Chuyển cấp lên CRITICAL |
| 09:25 | Không biết | Không biết | UNKNOWN | HOLD | Giữ sự cố đang mở, chuỗi phục hồi về 0 |
| 09:30 | 1.000 | 2 | CLEAR | ALLOW | Chưa đạt điều kiện phục hồi |
| 09:35 | 1.000 | 1 | CLEAR | ALLOW | Xác nhận phục hồi lần 1 |
| 09:40 | 1.000 | 0 | CLEAR | ALLOW | Xác nhận phục hồi lần 2, đóng sự cố |

Tại 09:05, `3/1.000 = 0,3%` thấp hơn ngưỡng tỷ lệ WARN 0,5%, nhưng nhánh số lượng `m >= 3` đã đúng. Tại 09:10, kết quả vẫn là WARN nhờ nhánh số lượng. Tại 09:15, cả ngưỡng số lượng ERROR và ngưỡng tỷ lệ ERROR đều đúng.

Tại 09:25, không biết số vi phạm khác với có 0 vi phạm. Một lỗi kết nối không cho phép kết luận dữ liệu đã tốt lên. Hệ thống cần thông báo cho bên chịu trách nhiệm khả năng đánh giá; sự cố dữ liệu trước đó vẫn tồn tại với bằng chứng cuối cùng đã biết.

Tại 09:30, mức quan sát là CLEAR nhưng mức cao nhất của sự cố vẫn là CRITICAL. Hai trường thông tin này trả lời hai câu hỏi khác nhau. Việc đóng sự cố lúc 09:40 cũng không xóa lịch sử rằng sự cố từng đạt CRITICAL.

### 5.1. Các trường hợp ranh giới phải thử

| n | m | Tính toán | Kết quả |
|---:|---:|---|---|
| 100 | 1 | 1% và đủ hỗ trợ cho nhánh tỷ lệ | ERROR |
| 20 | 1 | 5% nhưng chưa bật nhánh tỷ lệ; số lượng dưới 3 | INFO |
| 20 | 10 | Nhánh số lượng ERROR đúng | ERROR |
| 1.000 | 50 | Ngưỡng CRITICAL bao gồm ranh giới 50 | CRITICAL |
| 1.000 | 2 | Dưới ngưỡng mở; tỷ lệ 0,2% lớn hơn ngưỡng phục hồi | CLEAR, chưa phục hồi |
| 1.000 | 1 | 0,1%, đồng thời m <= 1 | Đủ một lần xác nhận phục hồi |
| 100 | 1 | Mức ERROR và không đạt tỷ lệ phục hồi | Không được đóng sự cố |
| 0 | 0 | Không có quần thể để tính tỷ lệ | EMPTY, HOLD |
| 100 | 101 | Vi phạm bất biến m <= n | UNKNOWN, HOLD |

Số 1 không tự động là “nhỏ” trong mọi phép kiểm tra. Trong fixture, một lỗi trên 100 đơn đã đạt ERROR. Số 2 không tự động có nghĩa sự cố chưa thể đóng trong mọi hệ thống; đó là kết quả của chính sách phục hồi cụ thể đang sử dụng.

## 6. SQL lấy số đo: giữ phạm vi và trạng thái thực thi

Đoạn SQL dưới đây là **fixture độc lập dùng cú pháp PostgreSQL**. Nó tạo dữ liệu ngay trong câu lệnh, không cần bảng sản xuất. Mã được cung cấp để đọc và thực hành; bài học này không thực thi mã trên môi trường của bạn.

```sql
WITH orders(snapshot_id, order_id, is_eligible, customer_reference) AS (
    VALUES
        ('candidate-001', 1, TRUE,  'customer-a'),
        ('candidate-001', 2, TRUE,  NULL),
        ('candidate-001', 3, TRUE,  'customer-c'),
        ('candidate-001', 4, TRUE,  'customer-d'),
        ('candidate-001', 5, TRUE,  'customer-e'),
        ('candidate-001', 6, FALSE, NULL)
),
eligible AS (
    SELECT snapshot_id, order_id, customer_reference
    FROM orders
    WHERE snapshot_id = 'candidate-001'
      AND is_eligible = TRUE
),
metrics AS (
    SELECT
        COUNT(*) AS eligible_count,
        COUNT(*) FILTER (
            WHERE customer_reference IS NULL
        ) AS missing_count
    FROM eligible
),
classified AS (
    SELECT
        eligible_count,
        missing_count,
        CASE
            WHEN eligible_count = 0 THEN 'EMPTY'
            WHEN missing_count >= 50
              OR (
                  eligible_count >= 100
                  AND missing_count::numeric * 100
                      >= eligible_count::numeric * 5
              ) THEN 'CRITICAL'
            WHEN missing_count >= 10
              OR (
                  eligible_count >= 100
                  AND missing_count::numeric * 100
                      >= eligible_count::numeric
              ) THEN 'ERROR'
            WHEN missing_count >= 3
              OR (
                  eligible_count >= 100
                  AND missing_count::numeric * 200
                      >= eligible_count::numeric
              ) THEN 'WARN'
            WHEN eligible_count < 100 AND missing_count > 0 THEN 'INFO'
            ELSE 'CLEAR'
        END AS observation_level
    FROM metrics
)
SELECT
    'candidate-001' AS snapshot_id,
    'orders_customer_reference_v1' AS rule_version,
    eligible_count,
    missing_count,
    CASE
        WHEN eligible_count > 0
        THEN missing_count::numeric / eligible_count
        ELSE NULL
    END AS violation_ratio,
    observation_level,
    CASE
        WHEN observation_level IN ('CRITICAL', 'ERROR', 'EMPTY')
            THEN 'HOLD'
        WHEN observation_level IN ('WARN', 'INFO')
            THEN 'ALLOW_WITH_NOTICE'
        ELSE 'ALLOW'
    END AS publication_decision
FROM classified;
```

Kết quả dự kiến bằng suy luận: `n = 5`, `m = 1`, tỷ lệ `0,2` tương ứng 20%, mức INFO và ALLOW_WITH_NOTICE. Đơn số 6 không thuộc mẫu số vì không đủ điều kiện. Tỷ lệ cao trên tập nhỏ không được dùng để vượt qua điều kiện hỗ trợ đã định.

Trong biểu thức WARN, `m * 200 >= n` tương đương `m / n >= 0,005` với `n > 0`. ERROR dùng `m * 100 >= n`, còn CRITICAL dùng `m * 100 >= 5 * n`. Ép sang `numeric` trước khi nhân giúp tránh phụ thuộc vào giới hạn phép nhân của kiểu số nguyên trong ví dụ PostgreSQL.

### 6.1. Truy vấn không chạy không thể trả một hàng UNKNOWN

Nếu cơ sở dữ liệu không kết nối được, bản thân câu SQL không có kết quả để tự tuyên bố UNKNOWN. Bộ điều phối hoặc tiến trình bao ngoài phải bắt lỗi và ghi một bản ghi đánh giá thất bại:

```json
{
  "evaluation_id": "eval-candidate-002-rule-v1",
  "snapshot_id": "candidate-002",
  "rule_version": "orders_customer_reference_v1",
  "evaluation_status": "UNKNOWN",
  "reason_code": "QUERY_TIMEOUT",
  "eligible_count": null,
  "missing_count": null,
  "publication_decision": "HOLD"
}
```

Không gán `eligible_count = 0` khi không đọc được nguồn. Giá trị 0 là một phép đo; NULL trong bản ghi trên diễn tả chưa biết.

Một lỗi khác là truy vấn chỉ lọc các dòng vi phạm rồi trả về rỗng. Không có dòng vi phạm có thể là kết quả hợp lệ của truy vấn đã chạy đầy đủ, nhưng cũng có thể do đường dẫn bảng sai hoặc tác vụ không hề chạy. Cần bằng chứng hoàn tất và tập kiểm tra bắt buộc để phân biệt, không suy luận từ việc “không thấy file lỗi”.

### 6.2. Snapshot và độ đầy đủ của phép kiểm tra

Cổng công bố cần gắn kết ba thứ:

1. Danh tính snapshot ứng viên.
2. Danh sách quy tắc bắt buộc cùng phiên bản.
3. Kết quả hoàn tất đáng tin cậy của từng quy tắc.

Nếu snapshot `candidate-003` cần ba kiểm tra mà mới có hai kết quả, cổng chưa đủ căn cứ cho qua. Không lấy kết quả PASS của snapshot trước để lấp vào, trừ khi một hợp đồng tái sử dụng kết quả được định nghĩa và kiểm chứng rõ ràng.

Đọc dữ liệu qua nhiều câu truy vấn mà bảng thay đổi giữa chừng cũng có thể tạo `m` và `n` không tương thích. Hãy dùng snapshot bất biến hoặc cơ chế đọc nhất quán phù hợp với nền tảng. Tên `snapshot_id` trong báo cáo chỉ hữu ích khi nó thực sự chỉ cùng một phiên bản dữ liệu.

## 7. Python minh họa bộ phân loại và vòng đời

Mã dưới đây là mô hình tham chiếu nhỏ cho fixture, dùng thư viện chuẩn Python. Nó không kết nối dịch vụ, không gửi thông báo và không sửa dữ liệu. Các sự kiện đầu ra biểu thị **ý định thông báo** để người học kiểm tra chính sách.

Giới hạn cố ý: một đối tượng `Tracker` chỉ xử lý một phạm vi và một phiên bản quy tắc. Đầu vào phải được sắp theo thời gian; mỗi snapshot có một quan sát cuối cùng trong chuỗi. Phát lại cùng `event_id` được bỏ qua. Một sự kiện khác cho snapshot đã nhận bị từ chối để không giả tạo hai lần xác nhận từ cùng dữ liệu. Trong hệ thống có kiểm tra lại một snapshot, bộ tiếp nhận phải chọn kết quả chuẩn, lưu lịch sử lần chạy và quy định cách sửa một kết quả trước đó.

```python
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

RANK = {"CLEAR": 0, "INFO": 1, "WARN": 2, "ERROR": 3, "CRITICAL": 4}

@dataclass(frozen=True)
class Assessment:
    level: str
    gate: str
    n: Optional[int]
    m: Optional[int]
    reason: str

def assess(n=None, m=None, available=True):
    if not available:
        return Assessment("UNKNOWN", "HOLD", None, None, "UNAVAILABLE")

    # bool là lớp con của int trong Python; type(...) is int loại bool.
    valid = (
        type(n) is int and type(m) is int
        and 0 <= m <= n
    )
    if not valid:
        return Assessment("UNKNOWN", "HOLD", None, None, "INVALID_METRICS")
    if n == 0:
        return Assessment("EMPTY", "HOLD", n, m, "EMPTY_REQUIRED_INPUT")

    if m >= 50 or (n >= 100 and m * 100 >= 5 * n):
        level = "CRITICAL"
    elif m >= 10 or (n >= 100 and m * 100 >= n):
        level = "ERROR"
    elif m >= 3 or (n >= 100 and m * 200 >= n):
        level = "WARN"
    elif n < 100 and m > 0:
        level = "INFO"
    else:
        level = "CLEAR"

    gate = (
        "HOLD" if level in ("ERROR", "CRITICAL")
        else "ALLOW_WITH_NOTICE" if level in ("WARN", "INFO")
        else "ALLOW"
    )
    return Assessment(level, gate, n, m, "EVALUATED")

def is_recovery_good(a):
    return (
        a.level in RANK
        and a.n >= 100
        and a.m <= 1
        and a.m * 1000 <= a.n
    )

class Tracker:
    def __init__(self):
        self.seen_events = {}
        self.seen_snapshots = set()
        self.last_at = None
        self.warning_streak = 0
        self.recovery_streak = 0
        self.incident_id = None
        self.peak_level = None
        self.episode_number = 0
        self.evaluation_issue_open = False

    def step(self, event_id, snapshot_id, at, assessment):
        # Cùng event_id phải có cùng nội dung; khác nội dung là xung đột.
        fingerprint = (snapshot_id, at, assessment)
        if event_id in self.seen_events:
            if self.seen_events[event_id] != fingerprint:
                raise ValueError("event_id reused with different content")
            return ["DUPLICATE_IGNORED"]

        if snapshot_id in self.seen_snapshots:
            raise ValueError("snapshot already accepted in this fixture")
        if self.last_at is not None and at <= self.last_at:
            raise ValueError("observations must be strictly time-ordered")

        self.seen_events[event_id] = fingerprint
        self.seen_snapshots.add(snapshot_id)
        self.last_at = at
        a = assessment
        actions = []

        # Vấn đề đánh giá có vòng đời riêng với sự cố dữ liệu.
        if a.level in ("UNKNOWN", "EMPTY"):
            self.warning_streak = 0
            self.recovery_streak = 0
            if not self.evaluation_issue_open:
                self.evaluation_issue_open = True
                actions.append("EVALUATION_ISSUE_OPEN")
            return actions

        if self.evaluation_issue_open:
            self.evaluation_issue_open = False
            actions.append("EVALUATION_ISSUE_RESOLVED")

        if self.incident_id is None:
            self.warning_streak = (
                self.warning_streak + 1 if a.level == "WARN" else 0
            )
            should_open = (
                a.level in ("ERROR", "CRITICAL")
                or self.warning_streak >= 2
            )
            if should_open:
                self.episode_number += 1
                self.incident_id = f"episode-{self.episode_number:03d}"
                self.peak_level = a.level
                self.warning_streak = 0
                self.recovery_streak = 0
                actions.append(f"OPEN:{self.incident_id}:{a.level}")
            return actions

        if RANK[a.level] > RANK[self.peak_level]:
            self.peak_level = a.level
            actions.append(f"ESCALATE:{self.incident_id}:{a.level}")

        self.recovery_streak = (
            self.recovery_streak + 1 if is_recovery_good(a) else 0
        )
        if self.recovery_streak >= 2:
            actions.append(
                f"RESOLVE:{self.incident_id}:peak={self.peak_level}"
            )
            self.incident_id = None
            self.peak_level = None
            self.warning_streak = 0
            self.recovery_streak = 0
        return actions

fixture = [
    ("09:00", 1000, 0, True),
    ("09:05", 1000, 3, True),
    ("09:10", 1000, 4, True),
    ("09:15", 1000, 12, True),
    ("09:20", 1000, 55, True),
    ("09:25", None, None, False),
    ("09:30", 1000, 2, True),
    ("09:35", 1000, 1, True),
    ("09:40", 1000, 0, True),
]

tracker = Tracker()
for index, (hhmm, n, m, available) in enumerate(fixture):
    at = datetime.fromisoformat(f"2030-01-15T{hhmm}:00+00:00")
    result = assess(n, m, available)
    actions = tracker.step(
        event_id=f"event-{index:02d}",
        snapshot_id=f"candidate-{index:02d}",
        at=at,
        assessment=result,
    )
    print(hhmm, result.level, result.gate, actions)
```

Đầu ra dự kiến bằng suy luận, chưa phải nhật ký thực thi:

```text
09:00 CLEAR ALLOW []
09:05 WARN ALLOW_WITH_NOTICE []
09:10 WARN ALLOW_WITH_NOTICE ['OPEN:episode-001:WARN']
09:15 ERROR HOLD ['ESCALATE:episode-001:ERROR']
09:20 CRITICAL HOLD ['ESCALATE:episode-001:CRITICAL']
09:25 UNKNOWN HOLD ['EVALUATION_ISSUE_OPEN']
09:30 CLEAR ALLOW ['EVALUATION_ISSUE_RESOLVED']
09:35 CLEAR ALLOW []
09:40 CLEAR ALLOW ['RESOLVE:episode-001:peak=CRITICAL']
```

Ở 09:30, sự kiện RESOLVED chỉ thuộc vấn đề khả năng đánh giá. Sự cố `episode-001` chưa đóng. Giao diện hoặc hệ thống nhận thông báo cần hiển thị loại sự cố rõ ràng, tránh để từ “đã khôi phục” khiến người đọc hiểu nhầm toàn bộ vấn đề dữ liệu đã kết thúc.

### 7.1. Những phần phải bổ sung trước một triển khai thật

Mô hình trên giữ trạng thái trong bộ nhớ nên khởi động lại sẽ mất lịch sử. Một hệ thống vận hành cần ít nhất:

- Kho trạng thái bền vững và cơ chế cập nhật nguyên tử theo phạm vi.
- Danh tính sự cố có thể phân biệt giữa môi trường, sản phẩm, quy tắc, phiên bản và từng đợt.
- Cơ chế chống hai tiến trình cùng mở sự cố.
- Hàng đợi hoặc hộp thư gửi bền vững để việc ghi trạng thái và ý định thông báo không lệch nhau.
- Chính sách cho dữ liệu đến muộn, sự kiện không đúng thứ tự, kiểm tra lại và thay phiên bản.
- Bằng chứng đã gửi, nhận kỹ thuật, tiếp nhận bởi con người và xử lý xong được ghi riêng.
- Giám sát độ trễ, lỗi của chính tiến trình đánh giá và tình trạng kênh thông báo.

Chỉ ghi `incident_open = true` rồi gửi mạng có thể mất thông báo nếu tiến trình chết ở giữa. Chỉ gửi mạng rồi mới ghi trạng thái có thể gửi trùng khi chạy lại. Cần thiết kế độ bền và chống trùng ở ranh giới đó; thêm một biến trong bộ nhớ không giải quyết được.

Mã này không triển khai mục tiêu thời gian tiếp nhận hay nhắc lại khi chưa có người xử lý. Những mục tiêu đó thuộc quy trình vận hành ở phần sau và cần một bộ lập lịch riêng.


## 8. Diễn giải mức độ trong dbt

dbt có cấu hình `severity` với hai giá trị `error` và `warn`. Khi dùng `severity: error`, dbt kiểm tra `error_if` trước; nếu điều kiện lỗi không đúng, nó tiếp tục xét `warn_if`. Khi dùng `severity: warn`, nhánh `error_if` được bỏ qua. Vì vậy, INFO/WARN/ERROR/CRITICAL của fixture là chính sách ứng dụng bên ngoài, không phải bốn mức nguyên bản của dbt. [Tài liệu dbt về severity](https://docs.getdbt.com/reference/resource-configs/severity).

### 8.1. Đừng nhầm giá trị thất bại với tỷ lệ

Trong data test, `fail_calc` mặc định là `count(*)` trên tập kết quả kiểm tra. Có thể tùy chỉnh phép tính này; khi đó cần hiểu đơn vị mới của giá trị thất bại. [Tài liệu dbt về fail_calc](https://docs.getdbt.com/reference/resource-configs/fail_calc).

Ví dụ sau là **một singular data test cần dự án dbt và model `orders_candidate`**. Đây không phải chương trình SQL độc lập và chưa được chạy trong bài học.

```sql
{{ config(
    severity='error',
    error_if='>=10',
    warn_if='>=3',
    fail_calc='count(*)'
) }}

select
    order_id
from {{ ref('orders_candidate') }}
where is_eligible = true
  and customer_reference is null
```

Với tập kết quả có 12 dòng, giá trị thất bại là 12 và đạt `error_if`. Với 4 dòng, nó chưa đạt ERROR nhưng đạt WARN. Với 2 dòng, cả hai ngưỡng đều chưa đạt, dù vẫn có bản ghi vi phạm.

Cấu hình này chỉ minh họa **nhánh số lượng**. Nó không thực hiện toàn bộ chính sách fixture: không biết mẫu số, chưa xử lý tập rỗng, không có bốn mức nghiệp vụ và không duy trì vòng đời sự cố.

Nếu sửa thành:

```yaml
severity: error
error_if: ">=0.005"
warn_if: ">=0.001"
```

trong khi vẫn dùng `count(*)`, giá trị 1 đã lớn hơn cả hai ngưỡng. Đó không phải lỗi ở mức “0,5%”. Bạn đang so số dòng với một số thập phân.

Có ba hướng rõ ràng hơn:

1. Giữ test đếm dòng để mô tả số vi phạm, rồi tính tỷ lệ và mức độ trong lớp chính sách có đủ `m`, `n`.
2. Viết test tổng hợp trả về dòng mô tả snapshot bị chặn, trong đó điều kiện SQL đã tính cả số lượng và tỷ lệ.
3. Dùng phép tính thất bại tùy chỉnh, đồng thời xác nhận kiểu giá trị và khả năng tương thích với công cụ nhận kết quả.

Không nên đổi `fail_calc` sang một biểu thức phần trăm rồi giả định mọi báo cáo hoặc bộ xử lý hiện có đều hiểu đơn vị đó. Đặc biệt, các phép tổng hợp trả NULL khi tập rỗng cần có cách xử lý rõ ràng.

### 8.2. Test tổng hợp cho cổng chặn

Ví dụ dưới đây chỉ biểu diễn **quyết định chặn**. Số dòng thất bại là 1 nếu snapshot bị chặn, 0 nếu không. Nó không đếm số đơn lỗi.

Giả định `orders_candidate` đã được ghim vào đúng một snapshot bất biến và dùng một adapter hỗ trợ cú pháp sau:

```sql
{{ config(
    severity='error',
    error_if='!=0',
    warn_if='!=0',
    fail_calc='count(*)'
) }}

with metrics as (
    select
        count(*) as eligible_count,
        coalesce(sum(
            case when customer_reference is null then 1 else 0 end
        ), 0) as missing_count
    from {{ ref('orders_candidate') }}
    where is_eligible = true
)
select
    eligible_count,
    missing_count,
    'required_input_empty_or_error_threshold' as blocker_reason
from metrics
where eligible_count = 0
   or missing_count >= 10
   or (
       eligible_count >= 100
       and cast(missing_count as decimal(38, 0)) * 100
           >= cast(eligible_count as decimal(38, 0))
   )
```

Vì mọi CRITICAL trong fixture cũng thỏa nhánh ERROR tương ứng, điều kiện chặn ERROR đã bao phủ CRITICAL. Một dòng tổng hợp có thể đại diện cho 1, 12 hoặc hàng nghìn đơn lỗi; người vận hành phải đọc thêm `missing_count` và `eligible_count`, không lấy “1 failure” làm số đơn lỗi.

Test này cũng chưa thay thế toàn bộ cổng công bố. Nếu truy vấn lỗi hoặc test không được chạy, không có kết quả đáng tin cậy để thông qua. Bộ điều phối phải xác nhận test đã hoàn tất cho đúng snapshot, đồng thời kiểm tra các quy tắc bắt buộc khác.

### 8.3. Giữ thông tin gốc khi ánh xạ mức độ

Một bản ghi tích hợp có thể chứa:

```json
{
  "tool": "dbt",
  "tool_test_status": "fail",
  "tool_failure_value": 1,
  "tool_failure_unit": "blocked_snapshot_summary_rows",
  "business_observation_level": "ERROR",
  "publication_decision": "HOLD",
  "eligible_count": 1000,
  "missing_count": 12,
  "violation_ratio": 0.012
}
```

Ánh xạ này tránh hai sai lầm: gọi mọi cảnh báo dbt là WARN nghiệp vụ mà không xét nội dung, hoặc coi CRITICAL là một giá trị có thể đặt trực tiếp vào `severity`.

Nếu tổ chức thay đổi cách xử lý cảnh báo của dbt ở mức lệnh chạy, cần ghi nhận cấu hình đó trong bằng chứng thực thi. Một test được cấu hình WARN nhưng bị nâng thành lỗi ở tầng lệnh chạy vẫn không tự xác định mức ảnh hưởng nghiệp vụ. Mức ảnh hưởng cần chính sách và dữ liệu riêng.

## 9. Trách nhiệm: mỗi bước cần một người hoặc vai trò cụ thể

Cảnh báo “gửi cho đội dữ liệu” thường thiếu đủ thông tin để xử lý. Ai phải tiếp nhận? Ai có thể sửa nguồn? Ai xác nhận việc sửa? Ai quyết định công bố lại? Một hộp thư chung không trả lời những câu hỏi đó.

Trong fixture, sử dụng các vai trò giả lập sau:

| Vai trò | Trách nhiệm trong tình huống học tập |
|---|---|
| Chủ sản phẩm dữ liệu | Giải thích hợp đồng và ảnh hưởng tới người dùng; duy trì ngưỡng |
| Người trực pipeline | Tiếp nhận, chẩn đoán ban đầu, giữ bằng chứng và điều phối xử lý |
| Chủ hệ thống nguồn | Sửa lỗi phát sinh từ ứng dụng hoặc nguồn thu thập |
| Người phụ trách nền tảng | Khôi phục khả năng chạy kiểm tra, kết nối và kênh thông báo |
| Người xác minh dữ liệu | Kiểm tra lại đúng snapshot sau sửa, đối chiếu điều kiện phục hồi |
| Người có quyền công bố | Quyết định công bố hoặc ngoại lệ theo phạm vi đã được giao |
| Đại diện người sử dụng | Xác nhận phạm vi sử dụng và tác động thực tế |

Một người có thể giữ nhiều vai trò trong đội nhỏ, nhưng trách nhiệm vẫn cần được ghi riêng. Người sửa lỗi không mặc nhiên có quyền thay ngưỡng hoặc miễn kiểm tra.

### 9.1. Phân công theo hành động

| Hành động | Chịu trách nhiệm thực hiện | Người quyết định cuối cùng trong fixture | Bằng chứng |
|---|---|---|---|
| Định nghĩa quy tắc và ngưỡng | Chủ sản phẩm dữ liệu | Chủ sản phẩm dữ liệu | Phiên bản hợp đồng và lý do |
| Tiếp nhận cảnh báo | Người trực pipeline | Người trực pipeline trong ca | Thời điểm, danh tính người nhận |
| Điều tra lỗi dữ liệu | Người trực cùng chủ hệ thống nguồn | Người trực điều phối sự cố | Giả thuyết, truy vết, phạm vi |
| Sửa nguồn hoặc biến đổi | Chủ hệ thống liên quan | Chủ hệ thống liên quan | Thay đổi và phiên bản chạy lại |
| Sửa lỗi phép đánh giá | Người phụ trách nền tảng | Người phụ trách nền tảng | Nguyên nhân và kết quả khôi phục |
| Xác nhận phục hồi | Người xác minh dữ liệu | Chủ sản phẩm dữ liệu | Kết quả theo điều kiện phục hồi |
| Công bố snapshot | Tiến trình cổng hoặc người được giao | Người có quyền công bố | Snapshot, quyết định và căn cứ |
| Miễn trừ tạm thời | Người đề nghị cùng người đánh giá ảnh hưởng | Người có quyền miễn trừ đã chỉ định | Phạm vi, hạn dùng, lý do, quyết định |

Đây là phân công để học, không phải danh sách chức danh bắt buộc. Trong hệ thống thực tế, cần thay các tên vai trò bằng định danh và tuyến dự phòng có thể tra cứu được.

### 9.2. Tiếp nhận không phải khắc phục

Các mốc sau phải tách biệt:

- **Đã tạo:** bộ kiểm tra ghi nhận sự kiện.
- **Đã gửi:** hệ thống thông báo chấp nhận yêu cầu gửi.
- **Đã nhận kỹ thuật:** kênh nhận báo thành công, nếu có bằng chứng.
- **Đã tiếp nhận:** một người xác nhận chịu trách nhiệm xử lý.
- **Đang xử lý:** đã bắt đầu các bước điều tra hoặc giảm tác động.
- **Đã xác minh phục hồi:** dữ liệu đạt điều kiện đã định.
- **Đã đóng:** sự cố được kết thúc với bằng chứng và kết quả rõ ràng.

Mã phản hồi thành công từ một webhook không chứng minh đã có người đọc. Nhấn “acknowledge” không chứng minh dữ liệu đã được sửa. Thay nhãn cảnh báo từ đỏ sang xanh mà không có phép đánh giá mới cũng không phải bằng chứng phục hồi.

### 9.3. Mục tiêu thời gian và chuyển cấp

Bảng dưới chỉ là **mục tiêu phản ứng giả lập** để luyện thiết kế. Không áp dụng như cam kết dịch vụ thực tế.

| Loại sự kiện | Mục tiêu tiếp nhận trong fixture | Nếu chưa tiếp nhận | Khi đã tiếp nhận nhưng chưa khắc phục |
|---|---|---|---|
| WARN đã đủ hai lần | Trong 30 phút từ lúc mở | Chuyển cho người trực dự phòng | Cập nhật tiến độ theo kế hoạch đã ghi |
| ERROR | Trong 10 phút | Chuyển cho người trực dự phòng và chủ sản phẩm | Đánh giá tác động, thống nhất lần cập nhật tiếp |
| CRITICAL | Trong 5 phút | Chuyển ngay tuyến dự phòng khi hết hạn | Điều phối liên quan và giữ nhịp cập nhật rõ ràng |
| UNKNOWN/EMPTY | Trong 10 phút | Chuyển cho người phụ trách nền tảng dự phòng | Khôi phục đánh giá hoặc làm rõ đầu vào |

Đồng hồ tiếp nhận bắt đầu từ thời điểm mở hoặc chuyển cấp cần phản hồi, không phải lúc người trực tình cờ mở bảng điều khiển. Nếu nâng từ ERROR lên CRITICAL, mục tiêu mới cần được tính và ghi lại theo chính sách; không để hạn WARN cũ vô tình kéo dài phản ứng.

Mục tiêu tiếp nhận không phải thời hạn chắc chắn sửa xong. Khắc phục có thể phụ thuộc dữ liệu nguồn, chạy lại hay quyết định của người dùng. Khi chưa biết thời gian hoàn tất, ghi điều đã biết, phần chưa biết và thời điểm cập nhật tiếp theo.

Nếu không tra được chủ sở hữu quy tắc, hệ thống cần tuyến dự phòng rõ ràng. Trong fixture, người trực pipeline nhận trước, còn chủ sản phẩm phải bổ sung ánh xạ sau đó. Thiếu chủ sở hữu không làm một snapshot bị HOLD tự chuyển sang ALLOW.

## 10. Thiết kế thông báo để người nhận có thể hành động

Một thông báo hữu ích trả lời ngắn gọn: chuyện gì xảy ra, ở đâu, ảnh hưởng có thể là gì, cần làm gì và tìm bằng chứng ở đâu.

Ví dụ payload an toàn cho fixture:

```json
{
  "event_type": "INCIDENT_ESCALATED",
  "environment": "training",
  "data_product": "orders_candidate",
  "rule_id": "orders_customer_reference",
  "rule_version": "v1",
  "policy_version": "thresholds_v1",
  "incident_id": "training-orders-ref-v1-episode-001",
  "snapshot_id": "candidate-0920",
  "evaluation_id": "eval-candidate-0920-v1",
  "observed_level": "CRITICAL",
  "incident_peak_level": "CRITICAL",
  "evaluation_status": "EVALUATED",
  "eligible_count": 1000,
  "missing_count": 55,
  "violation_ratio": 0.055,
  "violation_ratio_unit": "fraction_0_1",
  "publication_decision": "HOLD",
  "evaluated_at": "2030-01-15T09:20:00Z",
  "primary_owner_role": "pipeline_on_call",
  "next_action": "Acknowledge and inspect protected evidence",
  "evidence_ref": "training-report-0920",
  "runbook_ref": "orders-reference-training-runbook"
}
```

`evidence_ref` và `runbook_ref` là mã tài liệu giả lập của bài, không phải liên kết đang tồn tại. Trong triển khai thực tế, chúng cần dẫn đến nơi có nội dung phù hợp và quyền truy cập đúng.

Không đưa danh sách tên, địa chỉ, mã truy cập hoặc toàn bộ dòng nguồn vào kênh thông báo chung. Một số lượng vi phạm và tham chiếu báo cáo có kiểm soát thường đủ cho bước tiếp nhận. Báo cáo chi tiết vẫn phải có quyền, thời hạn lưu và phạm vi dữ liệu phù hợp.

Thông báo về UNKNOWN nên nói “chưa đánh giá được snapshot; đang giữ công bố” thay vì “55 đơn lỗi” nếu 55 chỉ là kết quả của snapshot trước. Có thể hiển thị kết quả gần nhất, nhưng phải kèm danh tính và thời điểm cũ.

### 10.1. Ba loại khóa khác nhau

| Khóa | Mục đích | Thành phần ví dụ |
|---|---|---|
| Khóa quan sát | Chống xử lý lại cùng một kết quả | evaluation_id hoặc run_id + snapshot_id + rule_version |
| Khóa sự cố | Theo dõi một đợt vi phạm liên tục | môi trường + sản phẩm + quy tắc + phiên bản + episode |
| Khóa gom nhóm | Trình bày nhiều cảnh báo liên quan cùng nhau | môi trường + pipeline + cửa sổ xử lý |

Không thêm `snapshot_id` vào khóa sự cố theo cách khiến mỗi snapshot tạo một sự cố mới. Ngược lại, không dùng một khóa quá rộng như “orders” để gộp cả môi trường thử nghiệm và sản xuất.

Thay phiên bản quy tắc cần chính sách chuyển trạng thái. Có thể kết thúc đợt cũ và mở đợt mới, hoặc liên kết hai phiên bản với một sự cố đang điều tra. Không âm thầm coi quan sát của hai định nghĩa khác nhau là hai bằng chứng phục hồi liên tiếp.

### 10.2. Gom nhóm, chống trùng và chờ đủ vi phạm

Các cơ chế này giải quyết vấn đề khác nhau:

- **Chờ đủ vi phạm:** quyết định khi nào một mẫu vi phạm đủ để mở sự cố; trong fixture là hai WARN liên tiếp.
- **Chống trùng:** cùng sự kiện được phát lại không tạo thêm lần gửi hoặc thêm một lần xác nhận.
- **Gom nhóm:** nhiều cảnh báo liên quan được trình bày trong một thông báo có cấu trúc.
- **Khoảng nhắc lại:** xác định khi nào cần nhắc về một sự cố vẫn mở.
- **Chống dao động:** yêu cầu điều kiện phục hồi khác điều kiện mở để tránh đóng/mở liên tục.
- **Chuyển cấp:** thay đổi tuyến hoặc độ khẩn cấp khi ảnh hưởng tăng hoặc chưa có người tiếp nhận.

Một khoảng chờ nhắc lại không nên làm mất chuyển cấp từ WARN lên CRITICAL. Một nhóm thông báo cũng không được che mất các phạm vi khác nhau cần người chịu trách nhiệm khác nhau.

Alertmanager hỗ trợ các cơ chế như định tuyến, gom nhóm, chống trùng, inhibition và silence cho thông báo. Những chức năng này giúp tổ chức việc gửi cảnh báo; chúng không tự định nghĩa chất lượng dữ liệu hay quyết định công bố snapshot. [Tài liệu Prometheus Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/).

### 10.3. Theo dõi không đồng nghĩa đánh thức người trực

Một chỉ số hữu ích trên dashboard chưa chắc cần một thông báo khẩn. Hãy chỉ ra hành động mà người nhận có thể và cần thực hiện khi nhận tín hiệu. Google SRE phân biệt các hình thức giám sát và nhấn mạnh việc cảnh báo phải phục vụ phản ứng của con người, thay vì tạo tín hiệu dồn dập thiếu khả năng hành động. [Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/).

Trong fixture, một WARN đơn lẻ được lưu nhưng chưa mở sự cố. Tuy vậy, một vi phạm bắt buộc nghiêm trọng không cần phải chờ cùng cơ chế. Số lần chờ phải được thiết kế theo hậu quả của việc trì hoãn, không sao chép máy móc từ một quy tắc khác.


## 11. Tắt tiếng, inhibition và miễn trừ không thay đổi sự thật đo được

Các thao tác giảm thông báo thường bị nhầm với sửa chất lượng dữ liệu.

| Thao tác | Tác động dự kiến | Điều không tự thay đổi |
|---|---|---|
| Tắt tiếng có thời hạn | Ngừng gửi một phạm vi thông báo trong khoảng thời gian | Kết quả đo, mức quan sát, cổng công bố |
| Inhibition | Giảm thông báo phụ thuộc khi đã có cảnh báo gốc phù hợp | Dữ liệu gốc và bằng chứng của từng phép kiểm tra |
| Tiếp nhận | Ghi người đang chịu trách nhiệm | Số vi phạm và tình trạng phục hồi |
| Miễn trừ công bố | Cho phép ngoại lệ theo thẩm quyền và phạm vi cụ thể | Kết quả đo và lịch sử vi phạm |
| Sửa ngưỡng | Thay đổi chính sách cho những đánh giá chịu phiên bản mới | Kết quả gốc và quyết định lịch sử |

Ví dụ, lỗi kết nối kho dữ liệu làm 20 quy tắc không đánh giá được. Có thể gom hoặc inhibition các thông báo phụ để người trực tập trung vào sự cố kết nối. Tuy nhiên, 20 quy tắc vẫn chưa có bằng chứng đạt yêu cầu. Cổng không được suy diễn chúng thành PASS vì thông báo đã giảm.

Trong bảo trì dự kiến, có thể tắt tiếng tuyến thông báo đúng môi trường và thời gian. Nếu pipeline vẫn tạo snapshot ứng viên, cổng phải tiếp tục áp dụng hợp đồng của nó, hoặc áp dụng một chính sách bảo trì được ghi rõ. Silence không tự cấp quyền công bố.

### 11.1. Một miễn trừ cần những thông tin gì?

Một hồ sơ miễn trừ giả lập có thể như sau:

```yaml
exception_id: training-exception-001
scope:
  environment: training
  data_product: orders_candidate
  snapshot_id: candidate-0915
  rule_version: orders_customer_reference_v1
raw_result:
  observed_level: ERROR
  eligible_count: 1000
  missing_count: 12
normal_publication_decision: HOLD
exception_decision: ALLOW_FOR_NAMED_TRAINING_CONSUMER
expires_at: "2030-01-15T10:00:00Z"
authority_role: designated_publication_authority
reason: "Consumer uses only aggregate counts for this exercise"
compensating_action: "Exclude affected join-dependent outputs"
evidence_ref: training-exception-review-001
```

Đây là ví dụ cấu trúc, không phải một miễn trừ đã được phê duyệt. Trong hệ thống thực tế, cần bằng chứng người có thẩm quyền đã quyết định và người dùng được thông tin đúng phạm vi.

Một miễn trừ tốt có giới hạn cụ thể: snapshot nào, quy tắc nào, người sử dụng nào, đến lúc nào và biện pháp giảm tác động là gì. Không dùng “tạm bỏ qua lỗi dữ liệu” làm ngoại lệ cho mọi snapshot tương lai.

Khi miễn trừ hết hạn, kết quả đo vẫn như cũ. Nếu chưa có snapshot mới đạt điều kiện, quy trình phải quay lại quyết định bình thường. Gia hạn cần một quyết định mới có lý do, không tự kéo dài vì không ai nhớ.

### 11.2. Không xóa kết quả cũ bằng cách nâng ngưỡng

Giả sử `m = 12` đã được ERROR theo `thresholds_v1`. Sau đó chính sách `thresholds_v2` nâng ngưỡng ERROR lên 20. Cần giữ:

- Kết quả đo ban đầu.
- Quyết định theo phiên bản v1 tại thời điểm đó.
- Lý do, người chịu trách nhiệm và hiệu lực của v2.
- Kết quả đánh giá lại, nếu có, dưới phiên bản v2.

Không sửa lịch sử thành “không có lỗi”. Thay chính sách để giảm thông báo có thể hợp lý sau phân tích ảnh hưởng, nhưng không chứng minh dữ liệu đã được khắc phục. Chỉ số “số cảnh báo giảm” cũng không đủ để kết luận chất lượng tăng.

## 12. Ngưỡng tĩnh, đường cơ sở và thay đổi theo thời gian

Ngưỡng tĩnh dễ giải thích và phù hợp với các ràng buộc rõ như khóa bắt buộc hay độ trễ tối đa. Nó cũng có giới hạn: cùng một số lượng có thể bình thường ở ngày cao điểm nhưng bất thường vào ngày ít giao dịch.

Một đường cơ sở theo lịch sử có thể bổ sung tín hiệu, chẳng hạn so lượng bản ghi vào thứ Hai với các thứ Hai tương tự. Trước khi dùng, cần quyết định:

- Lịch sử nào được xem là hợp lệ và đủ đại diện?
- Có tách ngày trong tuần, giờ trong ngày, ngày nghỉ hoặc mùa vụ không?
- Thay đổi sản phẩm, nguồn hoặc quy mô có làm đường cơ sở cũ không còn phù hợp?
- Có loại giai đoạn lỗi đã biết khỏi việc học hay không?
- Khi không đủ lịch sử, dùng chính sách dự phòng nào?
- Ai chịu trách nhiệm xác nhận và thay phiên bản?

Không gọi một khoảng dao động được chọn tùy ý là “độ tin cậy 95%”. Một khẳng định thống kê cần phương pháp, giả định và cách kiểm định tương ứng. Trong fixture này, điều kiện `n >= 100` chỉ là một quy tắc hỗ trợ được chọn để học.

Đường cơ sở cũng không thay thế ràng buộc cứng. Nếu việc trùng khóa không được phép, một lịch sử thường xuyên trùng khóa không khiến lần trùng tiếp theo trở thành chất lượng tốt. Có thể vừa lưu tín hiệu bất thường vừa giữ quy tắc bắt buộc.

Khi đổi ngưỡng, có thể đánh giá lại trên các kết quả đo lịch sử đủ đại diện để hiểu số cảnh báo dự kiến, các trường hợp quan trọng bị bỏ qua và khối lượng xử lý. Đây là đánh giá chính sách; không nên chỉ tối ưu cho việc giảm số lần đánh thức người trực.

## 13. Giám sát chính khả năng kiểm tra và thông báo

Một pipeline không báo lỗi trong ba ngày có thể là pipeline khỏe, cũng có thể là lịch kiểm tra đã ngừng chạy. Cần theo dõi cả tính đầy đủ của phép đánh giá.

Những tín hiệu vận hành hữu ích gồm:

| Tín hiệu | Câu hỏi |
|---|---|
| Số kiểm tra dự kiến và số hoàn tất | Có thiếu quy tắc bắt buộc không? |
| Tuổi của kết quả mới nhất | Kết quả còn phù hợp với snapshot đang dùng không? |
| Số lượng UNKNOWN/EMPTY | Đang có vấn đề thực thi hoặc đầu vào không? |
| Độ trễ từ đánh giá đến tạo sự kiện | Tầng chính sách có bị dồn hàng đợi không? |
| Ý định thông báo chưa gửi | Kênh gửi hoặc tiến trình gửi có bị tắc không? |
| Sự cố chưa có người tiếp nhận | Tuyến trách nhiệm có hoạt động không? |
| Tỷ lệ cảnh báo bị tắt tiếng và thời gian tồn tại | Có đang che khuất vấn đề kéo dài không? |
| Thời gian đến xác minh phục hồi | Việc sửa có đưa dữ liệu về điều kiện đã định không? |

Không trộn các loại thời gian thành một số duy nhất. “Thời gian tiếp nhận” tính đến lúc có người nhận trách nhiệm; “thời gian phục hồi” tính đến khi có bằng chứng đủ điều kiện. Nếu muốn đo ảnh hưởng người dùng, phải biết khi nào họ bắt đầu và ngừng chịu tác động, điều có thể khác thời điểm cảnh báo.

Một cảnh báo thử định kỳ có thể kiểm tra tuyến thông báo, nhưng cần gắn nhãn và phạm vi rõ để không bị hiểu là sự cố thật. Không dùng dữ liệu nhạy cảm để thử kênh. Bài học chỉ mô tả thiết kế này và không gửi thông báo tới bất kỳ ai.

## 14. Quy trình xử lý mẫu cho một ERROR

Quy trình dưới đây dùng tình huống `n = 1.000, m = 12`.

1. **Ghim bằng chứng.** Ghi snapshot, phiên bản quy tắc, thời điểm, số đo và quyết định HOLD. Không tiếp tục sửa dữ liệu trước khi biết kết quả đang nói về phiên bản nào.
2. **Tiếp nhận.** Người trực ghi nhận trách nhiệm; nếu chưa tiếp nhận trong mục tiêu giả lập thì tuyến dự phòng được kích hoạt.
3. **Xác định phạm vi.** Kiểm tra lỗi nằm ở nguồn, luồng thu thập hay phép biến đổi; xác định sản phẩm nào có thể đọc dữ liệu liên quan.
4. **Giảm tác động.** Giữ snapshot ứng viên, tiếp tục phục vụ bản đã công bố gần nhất nếu hợp đồng và sản phẩm cho phép. Không tự giả định mọi người dùng có thể chấp nhận dữ liệu cũ.
5. **Khắc phục.** Sửa nguyên nhân và tạo snapshot thay thế có danh tính mới, hoặc thực hiện quy trình sửa được hỗ trợ với bằng chứng phiên bản đầy đủ.
6. **Đánh giá lại.** Chạy các kiểm tra bắt buộc cho snapshot mới. Một quy tắc đạt không thay thế bằng chứng cho các quy tắc khác.
7. **Quyết định công bố.** Áp dụng cổng của snapshot mới. Trong fixture, CLEAR có thể ALLOW dù sự cố chưa đủ hai lần phục hồi.
8. **Xác nhận phục hồi.** Duy trì quan sát cho đến khi đủ hai lần hợp lệ theo chính sách. UNKNOWN giữa hai lần làm chuỗi về 0.
9. **Đóng và lưu diễn biến.** Ghi mức cao nhất, nguyên nhân đã xác định, phiên bản sửa, bằng chứng phục hồi và phần còn phải xử lý.

Nếu nguyên nhân chưa xác định, không buộc phải bịa một nguyên nhân để đóng phần tác động. Có thể ghi rõ “đã phục hồi theo bằng chứng; điều tra nguyên nhân tiếp tục trong công việc liên kết”, nếu quy trình của hệ thống cho phép. Ngược lại, biết nguyên nhân nhưng chưa có dữ liệu phục hồi cũng không đủ để tuyên bố đã khắc phục.

## 15. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ ghi “tỷ lệ lỗi cao” | Không biết tử số, mẫu số, đơn vị | Lưu m, n, tỷ lệ và tập đủ điều kiện |
| Chia cho tổng số dòng thay vì tập bắt buộc | Tỷ lệ bị pha loãng | Dùng cùng hợp đồng cho tử số và mẫu số |
| Xem truy vấn lỗi như 0 lỗi | Công bố khi chưa có bằng chứng | UNKNOWN và giữ cổng theo chính sách |
| Mỗi snapshot mở một sự cố mới | Nhiều thông báo cho một đợt liên tục | Tách khóa quan sát và khóa sự cố |
| Đếm lại cùng kết quả là một lần WARN mới | Mở hoặc đóng sự cố giả | Chống phát lại và xác nhận snapshot khác nhau |
| Dùng mức cao nhất để mô tả dữ liệu hiện tại | Người đọc không biết đã cải thiện hay chưa | Lưu observed_level và incident_peak_level riêng |
| Đóng sự cố ở lần đầu dưới ngưỡng mở | Dao động đóng/mở | Điều kiện phục hồi và chuỗi xác nhận riêng |
| Tắt tiếng rồi cho qua | Ngoại lệ không có căn cứ | Tách cấu hình thông báo và quyết định công bố |
| Đặt error_if theo phần trăm trên count(*) | Sai đơn vị ngưỡng | Kiểm tra fail_calc và cách tính tỷ lệ |
| Không có chủ sở hữu hoặc tuyến dự phòng | Cảnh báo tồn đọng | Gắn vai trò, lịch trực và đường chuyển cấp |
| Chỉ đếm số thông báo giảm | Có thể che giấu mất giám sát | Đo cả chất lượng, độ phủ và hiệu quả xử lý |

## 16. Bài tập thực hành

Các bài tập dùng chính fixture trong bài. Không cần truy cập hệ thống bên ngoài, gửi tin nhắn hay chạy mã để trả lời. Nếu thực hành mã, hãy dùng môi trường học riêng và dữ liệu giả lập.

### Bài 1. Phân loại và xét ranh giới

Cho các quan sát hợp lệ sau, mỗi dòng là một snapshot riêng:

| Dòng | n | m |
|---|---:|---:|
| A | 100 | 1 |
| B | 20 | 1 |
| C | 20 | 10 |
| D | 1.000 | 2 |
| E | 1.000 | 3 |
| F | 1.000 | 50 |
| G | 100 | 0 |
| H | 0 | 0 |

Với mỗi dòng, xác định mức/trạng thái và quyết định cổng. Dòng nào đủ làm **một lần** xác nhận phục hồi? Giải thích vì sao D và G không tương đương trong việc phục hồi.

### Bài 2. Phép kiểm tra không chạy

Một snapshot cần ba kiểm tra bắt buộc:

- Kiểm tra khóa trùng đã hoàn tất, không có vi phạm.
- Kiểm tra tham chiếu khách hàng hết thời gian chờ.
- Kiểm tra độ tươi chưa có bản ghi thực thi.

Một báo cáo tổng hợp chỉ đếm số dòng lỗi có sẵn và trả về 0.

Hãy xác định cổng có đủ căn cứ ALLOW hay không. Viết ba thông tin cần bổ sung vào bản ghi đánh giá và phân công hướng xử lý. Có được dùng kết quả “đạt” của snapshot trước cho hai kiểm tra thiếu hay không?

### Bài 3. Chuỗi phục hồi, phát lại và sự cố riêng

Giả sử đã có sự cố dữ liệu đang mở với mức cao nhất ERROR. Xét chuỗi:

| Thời điểm | n | m | Tình trạng |
|---|---:|---:|---|
| 10:00 | 1.000 | 1 | Hợp lệ, snapshot S1, event E1 |
| 10:01 | 1.000 | 1 | Phát lại đúng E1/S1 |
| 10:05 | Không biết | Không biết | UNKNOWN, snapshot S2 |
| 10:10 | 1.000 | 1 | Hợp lệ, snapshot S3 |
| 10:15 | 1.000 | 0 | Hợp lệ, snapshot S4 |

Hãy xác định chuỗi phục hồi sau từng dòng, thời điểm đóng sự cố dữ liệu và vòng đời của vấn đề khả năng đánh giá. Vì sao chỉ lấy hai kết quả hợp lệ gần nhất rồi bỏ qua UNKNOWN có thể sai chính sách?

### Bài 4. Đọc cấu hình dbt

Một singular data test trả 4 dòng đơn hàng vi phạm và dùng:

```yaml
severity: error
error_if: ">=0.005"
warn_if: ">=0.001"
fail_calc: "count(*)"
```

Người viết nói rằng đây là ERROR khi tỷ lệ đạt 0,5%, WARN khi đạt 0,1%.

Hãy chỉ ra lỗi diễn giải, kết quả mức dbt dự kiến và hai cách thiết kế lại. Nếu đổi `severity` thành `warn` mà giữ nguyên các ngưỡng thì có còn đi vào nhánh `error_if` hay không?

### Bài 5. Chống trùng, gom nhóm và chuyển cấp

Pipeline tạo một snapshot mỗi năm phút. Có sáu snapshot liên tiếp ở WARN; sự cố đã mở ở snapshot thứ hai. Một giờ sau có một snapshot CRITICAL trong khi bộ gửi đang áp dụng khoảng nhắc lại 30 phút.

Một thiết kế dùng khóa sự cố:

```text
environment + data_product + rule_id + snapshot_id
```

Thiết kế này có vấn đề gì? Đề xuất khóa quan sát và khóa sự cố phù hợp hơn. Có nên đợi hết khoảng nhắc lại mới thông báo chuyển cấp CRITICAL không? Nêu thêm một nguy cơ của việc gom mọi môi trường vào cùng nhóm.

### Bài 6. Tiếp nhận, trách nhiệm và ngoại lệ

Một cảnh báo ERROR được gửi thành công qua webhook. Không có người tiếp nhận. Người sửa nguồn đề nghị “tắt cảnh báo và cho công bố” để tránh ảnh hưởng tiến độ.

Hãy phân biệt bốn quyết định: gửi thành công, tiếp nhận, tắt tiếng và miễn trừ công bố. Theo phân công fixture, ai nhận việc trước, ai sửa nguồn, ai có quyền quyết định ngoại lệ? Hồ sơ ngoại lệ cần tối thiểu những giới hạn nào?

### Bài 7. Viết payload và xử lý dữ liệu nhạy cảm

Bạn có kết quả `n = 1.000, m = 12` của snapshot `candidate-ex7`. Người vận hành muốn gửi toàn bộ 12 dòng, gồm tên và địa chỉ khách hàng, vào kênh chung.

Hãy viết một payload gọn không chứa dữ liệu nhận diện, có đủ thông tin để tiếp nhận và mở bằng chứng. Chỉ rõ mức quan sát, đơn vị tỷ lệ, cổng và vai trò chịu trách nhiệm ban đầu. Giải thích vì sao một liên kết báo cáo cũng cần kiểm soát quyền.

### Bài 8. Thay ngưỡng và đánh giá hiệu quả

Sau một tuần, số cảnh báo nhiều. Một đề xuất nâng mọi ngưỡng lên gấp đôi và xóa các sự cố cũ để dashboard “sạch hơn”. Một đề xuất khác giữ ngưỡng ràng buộc cứng, đánh giá kết quả lịch sử, thêm gom nhóm và cải thiện tuyến trách nhiệm.

Hãy nêu:

1. Những bằng chứng cần có trước khi thay ngưỡng.
2. Cách giữ lịch sử theo phiên bản.
3. Ba chỉ số ngoài số lượng thông báo để đánh giá hiệu quả.
4. Cách xử lý khi lịch sử chứa một giai đoạn lỗi kéo dài mà một mô hình đường cơ sở có thể học thành “bình thường”.

## 17. Đáp án và hướng dẫn giải

### Đáp án bài 1

| Dòng | Mức/trạng thái | Cổng | Một lần phục hồi tốt? |
|---|---|---|---|
| A | ERROR | HOLD | Không |
| B | INFO | ALLOW_WITH_NOTICE | Không |
| C | ERROR | HOLD | Không |
| D | CLEAR | ALLOW | Không |
| E | WARN | ALLOW_WITH_NOTICE | Không |
| F | CRITICAL | HOLD | Không |
| G | CLEAR | ALLOW | Có |
| H | EMPTY | HOLD | Không |

A có tỷ lệ 1% và đủ `n >= 100` nên đạt ERROR, dù số lượng chỉ là 1. B chưa bật nhánh tỷ lệ và không vượt ngưỡng số lượng. C đạt ERROR vì `m >= 10`. D dưới ngưỡng mở nhưng `m = 2` và tỷ lệ 0,2% chưa đạt điều kiện phục hồi. E đạt WARN theo số lượng. F nằm đúng ranh giới CRITICAL.

G có `n = 100`, `m = 0`, đủ cả ba điều kiện phục hồi. D có n lớn hơn nhưng vẫn không đạt vì chính sách yêu cầu đồng thời số lượng và tỷ lệ. Một lần phục hồi tốt chưa đủ đóng sự cố; cần hai lần hợp lệ liên tiếp trên hai snapshot khác nhau.

### Đáp án bài 2

Chưa đủ căn cứ ALLOW. Một kiểm tra UNKNOWN và một kiểm tra chưa thực hiện không được biến thành PASS bằng cách đếm các file lỗi hiện có.

Ba thông tin có thể bổ sung:

- Danh sách kiểm tra bắt buộc cùng phiên bản và trạng thái hoàn tất của từng kiểm tra.
- Snapshot, evaluation_id, thời điểm dự kiến/hoàn tất và mã lý do như QUERY_TIMEOUT hoặc NOT_EVALUATED.
- Quyết định HOLD cùng tham chiếu bằng chứng và vai trò xử lý.

Người trực pipeline tiếp nhận và điều phối. Người phụ trách nền tảng xử lý lỗi thực thi/kết nối; người sở hữu quy tắc tham gia nếu lỗi nằm ở cấu hình hoặc logic kiểm tra.

Kết quả snapshot trước chỉ mô tả dữ liệu trước. Không thay thế hai kết quả còn thiếu nếu chưa có một hợp đồng tái sử dụng kết quả được chứng minh. Trong fixture không có hợp đồng đó, nên phải đánh giá đúng snapshot.

### Đáp án bài 3

- 10:00: chuỗi phục hồi là 1.
- 10:01: phát lại không làm chuỗi tăng; vẫn là 1.
- 10:05: UNKNOWN làm chuỗi về 0, mở vấn đề khả năng đánh giá. Sự cố dữ liệu vẫn mở.
- 10:10: phép đánh giá hoạt động lại, vấn đề khả năng đánh giá được kết thúc; chuỗi phục hồi dữ liệu là 1.
- 10:15: chuỗi phục hồi là 2, đóng sự cố dữ liệu với mức cao nhất lịch sử ERROR.

Lấy hai quan sát hợp lệ gần nhất và bỏ UNKNOWN sẽ bỏ qua yêu cầu liên tiếp. Chính sách cố ý xem khoảng chưa biết là đứt đoạn bằng chứng. Phát lại cũng không phải một snapshot mới hay một phép xác nhận độc lập.

### Đáp án bài 4

`fail_calc` là `count(*)` nên giá trị thất bại bằng 4, đơn vị là dòng kết quả test. Điều kiện `4 >= 0.005` đúng; dbt dự kiến phân loại lỗi theo nhánh ERROR. Không có mẫu số nào được dùng để tính phần trăm.

Hai cách thiết kế lại:

- Đặt ngưỡng số lượng rõ ràng và dùng lớp chính sách khác tính tỷ lệ từ m/n.
- Viết test tổng hợp tính m/n trên đúng tập đủ điều kiện rồi trả về một dòng nếu snapshot bị chặn. Khi đó cần ghi rõ đơn vị thất bại là dòng tổng hợp bị chặn.

Nếu dùng phép tính thất bại tùy chỉnh, phải kiểm tra kiểu dữ liệu, giá trị khi tập rỗng và khả năng tương thích của công cụ nhận kết quả.

Khi `severity: warn`, dbt bỏ qua `error_if` và xét nhánh cảnh báo. Không thể dùng cấu hình này để tạo mức CRITICAL nghiệp vụ.

### Đáp án bài 5

Đưa `snapshot_id` vào khóa sự cố khiến một đợt liên tục có thể bị tách thành sáu sự cố, làm tăng thông báo và phân tán bằng chứng.

Một thiết kế tốt hơn cho fixture:

```text
Khóa quan sát:
  environment + rule_version + snapshot_id + evaluation_id

Khóa sự cố:
  environment + data_product + rule_id + rule_version + episode_id
```

Khóa quan sát cần ổn định khi phát lại cùng kết quả; không tạo evaluation_id mới cho cùng một sự kiện chỉ để vượt chống trùng. Việc chạy lại thực sự cần định danh lần chạy và chính sách chọn kết quả riêng.

CRITICAL là chuyển cấp có ý nghĩa, nên không bị khoảng nhắc lại của cùng mức che khuất. Cơ chế gửi cần cho phép sự kiện chuyển cấp đi qua theo chính sách. Khoảng nhắc lại chỉ điều tiết các thông báo lặp không có thay đổi cần hành động.

Gom cả môi trường học và sản xuất vào một nhóm có thể gây nhầm phạm vi và tuyến xử lý. Nếu dùng nhóm hiển thị chung, từng thành viên vẫn phải giữ nhãn môi trường, mức độ và người chịu trách nhiệm.

### Đáp án bài 6

Gửi thành công chỉ chứng minh bước kỹ thuật. Tiếp nhận cần một người xác nhận trách nhiệm. Tắt tiếng thay đổi việc gửi thông báo. Miễn trừ công bố là một quyết định khác, có thể thay đổi cách xử lý snapshot trong phạm vi được cho phép.

Trong fixture:

- Người trực pipeline nhận việc và điều phối.
- Chủ hệ thống nguồn sửa lỗi phát sinh ở nguồn.
- Người có quyền công bố/miễn trừ được chỉ định quyết định ngoại lệ.

Người sửa nguồn không tự có quyền cấp ngoại lệ vì đang sửa. Hồ sơ tối thiểu phải ghi môi trường, sản phẩm, snapshot, quy tắc/phiên bản, kết quả gốc, lý do, người sử dụng được phép, biện pháp giảm tác động, người quyết định, thời điểm bắt đầu và hạn kết thúc. Cần giữ cả quyết định bình thường HOLD và quyết định ngoại lệ.

Nếu chưa có người tiếp nhận trong mục tiêu giả lập, chuyển tuyến dự phòng. Không dùng việc webhook thành công để dừng đồng hồ tiếp nhận.

### Đáp án bài 7

Một payload phù hợp:

```json
{
  "event_type": "INCIDENT_OPENED",
  "environment": "training",
  "data_product": "orders_candidate",
  "snapshot_id": "candidate-ex7",
  "rule_version": "orders_customer_reference_v1",
  "policy_version": "thresholds_v1",
  "evaluation_status": "EVALUATED",
  "observed_level": "ERROR",
  "eligible_count": 1000,
  "missing_count": 12,
  "violation_ratio": 0.012,
  "violation_ratio_unit": "fraction_0_1",
  "publication_decision": "HOLD",
  "primary_owner_role": "pipeline_on_call",
  "evidence_ref": "protected-training-report-ex7",
  "next_action": "Acknowledge and inspect the protected report"
}
```

Tỷ lệ 0,012 tương ứng 1,2%, đạt ERROR. Payload không chứa tên hoặc địa chỉ. Trong hệ thống thật còn cần định danh sự cố, evaluation_id và các thời điểm thực tế để truy vết; không được tự điền thời điểm giả như một bằng chứng đã xảy ra.

Liên kết báo cáo không tự bảo đảm an toàn. Nếu ai có liên kết cũng xem được, việc gửi liên kết vào kênh chung vẫn có thể mở rộng truy cập ngoài phạm vi cần thiết. Báo cáo cần kiểm soát danh tính và quyền trên nội dung chi tiết.

### Đáp án bài 8

Trước khi đổi ngưỡng, cần có phân tích ảnh hưởng người dùng, phân bố số đo theo thời gian và quy mô, các đợt lỗi đã biết, các cảnh báo không cần hành động, các lỗi bị bỏ sót và khối lượng xử lý thực tế. Nên đánh giá chính sách đề xuất trên kết quả lịch sử phù hợp, xem cả trường hợp ranh giới và mùa vụ.

Giữ số đo gốc, phiên bản ngưỡng, quyết định lúc phát sinh và lý do thay đổi. Nếu tính lại theo phiên bản mới, lưu kết quả đánh giá lại riêng; không xóa sự cố cũ để làm số liệu đẹp hơn.

Ba nhóm chỉ số có thể chọn:

- Độ phủ kiểm tra và tuổi kết quả cho các snapshot bắt buộc.
- Thời gian tiếp nhận, số sự cố chưa có người nhận và tính đầy đủ của tuyến dự phòng.
- Thời gian đến xác minh phục hồi hoặc ảnh hưởng thực tế đến người dùng.

Có thể bổ sung tỷ lệ thông báo dẫn tới hành động có ích, số lần tái phát và số ngoại lệ hết hạn chưa xử lý. Cách đo phải có định nghĩa rõ, tránh chỉ tối ưu một con số.

Giai đoạn lỗi đã biết cần được gắn nhãn, điều tra và xử lý trong thiết kế tập lịch sử. Không để một đường cơ sở học lỗi kéo dài thành chuẩn mới mà không xem xét. Ràng buộc bắt buộc vẫn được giữ độc lập với tín hiệu bất thường.

## 18. Tự đối chiếu trước khi áp dụng vào một sản phẩm dữ liệu

Khi chuyển từ fixture sang thiết kế thật, hãy viết được câu trả lời cụ thể cho các câu sau:

- Phép đo dùng tập đủ điều kiện và đơn vị nào; xử lý tập rỗng hoặc chưa biết ra sao?
- Mỗi mức độ gắn với ảnh hưởng và hành động nào; ranh giới dùng `>` hay `>=`?
- Cổng xét từng snapshot hay giữ cả luồng; ai được quyết định ngoại lệ?
- Điều kiện mở, chuyển cấp và phục hồi có phân biệt rõ không?
- Phát lại, kiểm tra lại và thay phiên bản có thể làm tăng sai chuỗi xác nhận không?
- Ai tiếp nhận, ai sửa, ai xác minh, ai quyết định công bố và tuyến dự phòng là gì?
- Tắt tiếng có phạm vi và hạn dùng không; kết quả gốc có còn được lưu không?
- Có phát hiện được kiểm tra thiếu, kết quả cũ và kênh thông báo hỏng không?

Một chính sách vận hành có ích cần biến số đo thành hành động có người chịu trách nhiệm, đồng thời giữ đủ bằng chứng để giải thích quyết định sau này. Giá trị của ngưỡng nằm ở mối liên hệ rõ ràng đó, không chỉ ở con số được đặt trong cấu hình.
