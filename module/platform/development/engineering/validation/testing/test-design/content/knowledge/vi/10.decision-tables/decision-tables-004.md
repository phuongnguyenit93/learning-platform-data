# Phân biệt điều kiện không ảnh hưởng với tổ hợp không khả thi

Bảng quyết định (*Decision Table Testing*) mô tả cách hệ thống phản hồi khi nhiều điều kiện kết hợp. Khi bảng có nhiều điều kiện, số tổ hợp tăng nhanh. Để bảng dễ đọc và bộ test không phình to, người thiết kế thường rút gọn những điều kiện không ảnh hưởng đến kết quả của một quy tắc. Tuy nhiên, không phải tổ hợp nào có thể bỏ khỏi bảng cũng vì cùng một lý do.

Hai khái niệm cần phân biệt rõ:

- **Điều kiện không ảnh hưởng** (*don't care condition*): trong một quy tắc cụ thể, điều kiện có thể nhận một trong các giá trị được xét mà hành động hoặc kết quả quan sát vẫn không thay đổi.
- **Tổ hợp không khả thi** (*infeasible combination*): tổ hợp giá trị vi phạm ràng buộc của miền dữ liệu, quy tắc nghiệp vụ hoặc mô hình trạng thái, nên không thể là một tình huống hợp lệ trong miền hoạt động đang mô hình hóa.

Hai khái niệm này có thể cùng làm giảm số quy tắc cần biểu diễn, nhưng ý nghĩa và cách kiểm thử khác nhau. Dấu “không quan trọng” không có nghĩa dữ liệu mâu thuẫn; còn tổ hợp không khả thi không phải một giá trị có thể tùy ý bỏ qua. Tổ hợp đó có thể cần một test âm để xác minh hệ thống từ chối đầu vào sai.

## 1. Nhắc lại cấu trúc của bảng quyết định

Bảng quyết định mô tả quan hệ giữa các điều kiện và hành động. Mỗi cột thường đại diện cho một quy tắc (*rule*), các hàng điều kiện cho biết giá trị đầu vào và các hàng hành động cho biết hệ thống phải làm gì.

Ví dụ một chính sách mã giảm giá có ba điều kiện:

- Mã giảm giá còn hiệu lực?
- Khách hàng có đủ điều kiện sử dụng mã?
- Giá trị hàng hóa đạt ngưỡng tối thiểu?

Hành động có thể là chấp nhận mã hoặc từ chối mã. Với ba điều kiện nhị phân, bảng đầy đủ có tối đa \(2^3 = 8\) tổ hợp.

| Điều kiện / hành động | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Mã còn hiệu lực? | Có | Có | Có | Có | Không | Không | Không | Không |
| Khách đủ điều kiện? | Có | Có | Không | Không | Có | Có | Không | Không |
| Đơn đạt ngưỡng? | Có | Không | Có | Không | Có | Không | Có | Không |
| Chấp nhận mã | Có | Không | Không | Không | Không | Không | Không | Không |
| Từ chối mã | Không | Có | Có | Có | Có | Có | Có | Có |

Bảng đầy đủ thể hiện mọi tổ hợp nhị phân trước khi xét ràng buộc hoặc rút gọn. Đây là điểm xuất phát để xác định quy tắc nào có cùng hành động, điều kiện nào thật sự không ảnh hưởng và tổ hợp nào không thể xảy ra.

## 2. Điều kiện không ảnh hưởng (don't care) là gì?

Một điều kiện là không ảnh hưởng đối với một quy tắc khi giá trị của nó không làm thay đổi kết quả mà bảng đang mô tả. Nếu điều kiện có thể là Có hoặc Không mà hành động vẫn giống nhau, có thể biểu diễn bằng dấu gạch ngang `—` hoặc ký hiệu `-` theo quy ước của nhóm.

Ví dụ, giả sử chính sách quy định mã giảm giá không còn hiệu lực thì hệ thống luôn từ chối mã. Với mục tiêu chỉ kiểm tra quyết định chấp nhận hay từ chối, việc khách hàng đủ điều kiện hay đơn hàng đạt ngưỡng không làm thay đổi quyết định này.

| Điều kiện / hành động | R1 |
|---|:---:|
| Mã còn hiệu lực? | Không |
| Khách đủ điều kiện? | — |
| Đơn đạt ngưỡng? | — |
| Chấp nhận mã | Không |
| Từ chối mã | Có |

Hai dấu `—` nói rằng cả hai giá trị của từng điều kiện đều dẫn đến cùng hành động trong quy tắc này. Chúng không nói rằng hệ thống không nhận hoặc không kiểm tra các trường đó trong mọi tình huống.

### Điều kiện không ảnh hưởng luôn gắn với kết quả đang xét

Một điều kiện có thể không ảnh hưởng đến hành động này nhưng vẫn ảnh hưởng đến hành động khác.

Ví dụ khi mã giảm giá hết hạn:

- Quyết định chấp nhận hay từ chối: khách hàng đủ điều kiện và giá trị đơn có thể là don't care nếu mã hết hạn luôn bị từ chối.
- Lý do từ chối hiển thị: nếu hệ thống luôn báo “Mã đã hết hạn”, hai điều kiện đó cũng không ảnh hưởng đến thông báo.
- Báo cáo phân tích: nếu hệ thống phải ghi nhận thêm lý do “khách không đủ điều kiện” hoặc “đơn chưa đạt ngưỡng”, các điều kiện có thể vẫn ảnh hưởng đến dữ liệu báo cáo.
- Audit log: nếu log phải ghi mọi nguyên nhân vi phạm, các điều kiện đó không còn là don't care đối với đầu ra audit.

Vì vậy, trước khi đánh dấu `—`, hãy xác định rõ bảng đang mô hình hóa đầu ra nào: quyết định nghiệp vụ, mã lỗi, thông báo, tác động phụ, log hay toàn bộ kết quả quan sát được.

## 3. Kiểm tra một điều kiện có thật sự là don't care không

Không nên đánh dấu một điều kiện là không ảnh hưởng chỉ vì muốn giảm số cột. Hãy kiểm tra bằng cách thay đổi riêng điều kiện đó trong khi giữ các điều kiện còn lại của quy tắc không đổi.

Với một quy tắc có các điều kiện `A`, `B`, `C`, nếu muốn xác định `C` có phải don't care khi `A = Không` hay không, hãy so sánh hai trường hợp:

| A | B | C | Hành động |
|---|---|---|---|
| Không | Có | Có | Từ chối |
| Không | Có | Không | Từ chối |

Nếu mọi đầu ra thuộc phạm vi đang xét đều giống nhau, `C` có thể được rút gọn thành `—` trong ngữ cảnh `A = Không`. Tiếp tục kiểm tra khi `B = Không` để bảo đảm việc rút gọn đúng với toàn bộ vùng quy tắc.

Một quy trình xác minh thực tế:

1. Chọn một quy tắc hoặc nhóm tổ hợp có cùng điều kiện nền.
2. Giữ nguyên các điều kiện còn lại.
3. Đổi điều kiện đang xét từ Có sang Không và ngược lại.
4. So sánh tất cả hành động và kết quả quan sát có liên quan.
5. Chỉ dùng `—` nếu không có khác biệt theo phạm vi đầu ra đã định nghĩa.
6. Ghi lại giả định hoặc nguồn quy tắc chứng minh sự không ảnh hưởng.

Nếu một trong hai giá trị làm thay đổi mã lỗi, thông báo, trạng thái hoặc tác động phụ mà yêu cầu quan tâm, điều kiện đó không phải don't care cho bảng đang xây dựng.

### Don't care không đồng nghĩa với “chưa biết”

Các ký hiệu sau mang ý nghĩa khác nhau:

| Biểu diễn | Ý nghĩa | Cách xử lý |
|---|---|---|
| `Có` | Điều kiện đúng | Áp dụng đúng nhánh tương ứng |
| `Không` | Điều kiện sai | Áp dụng đúng nhánh tương ứng |
| `—` | Cả Có và Không đều không làm thay đổi kết quả của quy tắc này | Có thể rút gọn quy tắc |
| `?` / Unknown | Chưa biết hoặc chưa xác định được giá trị | Cần mô hình hóa hành vi dữ liệu không xác định nếu hệ thống có thể nhận nó |
| Null / thiếu | Không có giá trị hoặc không gửi thuộc tính | Xử lý theo hợp đồng dữ liệu; không tự coi là don't care |
| N/A | Không áp dụng theo ngữ cảnh | Phải nêu rõ lý do không áp dụng và khác với một điều kiện tùy ý |

Không được dùng dấu `—` để che giấu việc chưa đọc yêu cầu, thiếu dữ liệu hoặc chưa biết hệ thống xử lý thế nào.

## 4. Tổ hợp không khả thi là gì?

Tổ hợp không khả thi là tổ hợp giá trị không thể xuất hiện trong miền trạng thái hợp lệ của mô hình đang xét vì nó vi phạm một ràng buộc đã biết.

Nguồn ràng buộc có thể gồm:

- **Ràng buộc miền dữ liệu:** một trường chỉ nhận một trong các giá trị được định nghĩa.
- **Ràng buộc loại trừ:** hai lựa chọn không thể đồng thời đúng.
- **Ràng buộc phụ thuộc:** giá trị của trường này phụ thuộc vào trường khác.
- **Ràng buộc thời gian:** thời điểm kết thúc phải sau thời điểm bắt đầu.
- **Ràng buộc trạng thái:** sự kiện chỉ hợp lệ trong một số trạng thái nhất định.
- **Ràng buộc số học:** tổng thành phần phải bằng tổng chung hoặc số lượng không vượt sức chứa.
- **Ràng buộc quy trình:** một bước không thể xảy ra trước bước tiền nhiệm bắt buộc.

Ví dụ, một đơn đặt chỗ có `start_at` và `end_at` với quy tắc `start_at < end_at`. Tổ hợp `start_at >= end_at` không thể là một đặt chỗ hợp lệ. Khi xây dựng bảng quyết định cho các hành vi của một đặt chỗ hợp lệ, các tổ hợp này nằm ngoài miền hợp lệ.

### Tổ hợp không khả thi cần có căn cứ

Không được gọi một tổ hợp là không khả thi chỉ vì nó hiếm gặp, khó tạo dữ liệu hoặc chưa thấy trong môi trường test. Cần có bằng chứng từ hợp đồng, quy tắc nghiệp vụ, mô hình dữ liệu, mô hình trạng thái hoặc ràng buộc kỹ thuật.

Ví dụ:

- `contact_method` là enum đơn trị chỉ nhận `EMAIL` hoặc `SMS`: giá trị đồng thời là cả hai không thể được biểu diễn trong trường enum đó.
- `child_count <= party_size`: `child_count = 4` cùng `party_size = 2` không thuộc miền đặt chỗ hợp lệ.
- Một đơn đã `CLOSED` không được chuyển trực tiếp sang `PENDING` theo state model đã phê duyệt: chuyển đổi này không phải chuyển đổi hợp lệ.

Nếu hệ thống có thể nhận đầu vào mâu thuẫn qua API, import hoặc tích hợp, tổ hợp đó vẫn có thể xuất hiện ở ranh giới hệ thống. Khi ấy, cần kiểm tra cách validation từ chối hoặc xử lý nó; không nên loại bỏ hoàn toàn khỏi chiến lược kiểm thử.

## 5. Phân biệt don't care và tổ hợp không khả thi

Hai khái niệm khác nhau ở câu hỏi cốt lõi:

- Don't care: **giá trị của điều kiện có làm thay đổi kết quả của quy tắc không?**
- Không khả thi: **tổ hợp giá trị này có thể tồn tại trong miền hợp lệ của mô hình không?**

| Tiêu chí | Don't care condition | Infeasible combination |
|---|---|---|
| Bản chất | Điều kiện không ảnh hưởng đến đầu ra của một quy tắc | Tổ hợp vi phạm ràng buộc hoặc không thể đạt được |
| Giá trị điều kiện | Có thể là Có hoặc Không | Một hoặc nhiều giá trị kết hợp không hợp lệ |
| Tác dụng trong bảng | Rút gọn nhiều quy tắc có cùng hành động | Loại tổ hợp khỏi tập quy tắc hợp lệ, hoặc đưa sang nhóm kiểm tra đầu vào sai |
| Cơ sở | So sánh đầu ra khi đổi giá trị điều kiện | Ràng buộc dữ liệu, logic, thời gian hoặc trạng thái |
| Ý nghĩa với test | Có thể chọn một đại diện nếu đầu ra thật sự không đổi | Có thể cần test âm để xác minh từ chối hoặc xử lý an toàn |
| Rủi ro nếu nhầm | Bỏ sót đầu ra khác biệt | Bỏ sót khả năng hệ thống nhận dữ liệu mâu thuẫn |

Một điều kiện có thể là don't care trong một quy tắc hợp lệ, trong khi một tổ hợp cụ thể của nhiều điều kiện lại không khả thi. Hai khái niệm không loại trừ nhau; chúng trả lời hai câu hỏi khác nhau.

## 6. Ví dụ don't care: mã giảm giá hết hiệu lực

Giả sử chính sách đơn giản chỉ yêu cầu xác định mã có được áp dụng hay không. Quy tắc được xác nhận:

1. Mã phải còn hiệu lực.
2. Khách hàng phải đủ điều kiện.
3. Đơn hàng phải đạt tối thiểu 300.000 đồng.
4. Nếu mã không còn hiệu lực, hệ thống từ chối mã.

Với đầu ra chỉ là chấp nhận/từ chối, khi mã không hiệu lực thì trạng thái khách hàng và giá trị đơn không làm thay đổi quyết định. Bốn tổ hợp có thể rút gọn thành một quy tắc:

| Điều kiện / hành động | R1 |
|---|:---:|
| Mã còn hiệu lực? | Không |
| Khách đủ điều kiện? | — |
| Đơn đạt ngưỡng? | — |
| Chấp nhận mã | Không |
| Từ chối mã | Có |

### Điều gì xảy ra nếu phải hiển thị lý do từ chối?

Giả sử yêu cầu bổ sung quy tắc ưu tiên thông báo: mã hết hạn luôn được thông báo trước mọi lý do khác. Khi đó, dù khách hàng không đủ điều kiện và đơn chưa đạt ngưỡng, thông báo vẫn là “Mã đã hết hạn”. Hai điều kiện còn lại tiếp tục là don't care đối với quyết định và thông báo.

Nhưng nếu yêu cầu quy định hệ thống phải trả về danh sách tất cả lý do không hợp lệ, khách hàng và giá trị đơn có thể ảnh hưởng đến nội dung phản hồi. Khi đó không thể dùng `—` cho đầu ra danh sách lỗi.

Ví dụ này cho thấy việc rút gọn phụ thuộc vào chính xác những hành động được đưa vào bảng. Hãy xác định rõ phạm vi kết quả trước khi đơn giản hóa.

## 7. Ví dụ tổ hợp không khả thi: ràng buộc giữa số khách và số trẻ

Giả sử quy tắc đặt chỗ quy định:

\[
1 \le party\_size \le 8
\]

\[
0 \le child\_count \le party\_size
\]

Nếu `party_size = 2`, `child_count = 3` vi phạm ràng buộc liên trường. Đây không phải don't care: hệ thống không được tùy ý chấp nhận hay bỏ qua điều kiện số trẻ. Tổ hợp này nằm ngoài miền đặt chỗ hợp lệ.

| `party_size` | `child_count` | Tính khả thi | Xử lý cần kiểm tra |
|---:|---:|---|---|
| 2 | 0 | Khả thi | Chấp nhận nếu các điều kiện khác hợp lệ |
| 2 | 1 | Khả thi | Chấp nhận nếu các điều kiện khác hợp lệ |
| 2 | 2 | Khả thi | Chấp nhận tại biên quan hệ |
| 2 | 3 | Không khả thi | Từ chối do số trẻ vượt tổng số khách |
| 0 | 0 | Không khả thi | Từ chối do `party_size` dưới giới hạn |
| 9 | 1 | Không khả thi | Từ chối do `party_size` vượt giới hạn |

### Không loại bỏ test âm

Khi lập bảng cho các đặt chỗ hợp lệ, có thể không đưa tổ hợp `party_size = 2`, `child_count = 3` vào các quy tắc nghiệp vụ hợp lệ. Nhưng vẫn cần một test validation riêng để xác minh:

- Yêu cầu bị từ chối với mã lỗi hoặc thông báo phù hợp.
- Không tạo đặt chỗ hợp lệ.
- Không giữ chỗ hoặc trừ sức chứa.
- Không gửi thông báo xác nhận.
- Log hoặc audit ghi nhận sự kiện theo yêu cầu.

Nếu bỏ tổ hợp này mà không kiểm tra ở lớp validation, hệ thống có thể nhận dữ liệu mâu thuẫn và tạo ra trạng thái sai.

## 8. Phân biệt tổ hợp không khả thi với tổ hợp không được phép

Trong thực tế, cần phân biệt thêm ba khái niệm:

1. **Không thể biểu diễn:** cấu trúc dữ liệu hoặc kiểu enum không cho phép tạo ra tổ hợp đó. Ví dụ một trường enum đơn trị không thể cùng lúc có hai giá trị.
2. **Không thể xảy ra trong mô hình hợp lệ:** tổ hợp vi phạm bất biến nghiệp vụ hoặc trạng thái. Ví dụ số trẻ lớn hơn tổng số khách.
3. **Có thể gửi nhưng không được phép:** đầu vào vẫn có thể đến API, nhưng hệ thống phải từ chối. Ví dụ khách gửi số trẻ lớn hơn tổng số khách trong payload.

Hai loại đầu có thể được xem là không khả thi trong miền hợp lệ. Loại thứ ba là tình huống kiểm thử âm có chủ đích. Không nên dùng cùng một nhãn rồi bỏ qua cả ba.

Ví dụ với lựa chọn liên hệ:

| Cách mô hình hóa | Tổ hợp `EMAIL` và `SMS` đồng thời | Cách xử lý |
|---|---|---|
| Một trường enum `contact_method` | Không thể biểu diễn hai giá trị cùng lúc | Kiểm tra enum hợp lệ và giá trị ngoài tập |
| Hai boolean `use_email`, `use_sms`, yêu cầu đúng một giá trị true | Có thể gửi cả hai true | Test âm xác minh validation từ chối tổ hợp |
| Hai kênh đều được phép, một kênh là chính | Tổ hợp cả hai true là hợp lệ | Kiểm tra quy tắc chọn kênh chính |

Không được kết luận tổ hợp `EMAIL = Có`, `SMS = Có` là không khả thi nếu mô hình sản phẩm cho phép cả hai kênh. Cần đọc đúng hợp đồng và cấu trúc dữ liệu.

## 9. Phát hiện tổ hợp không khả thi bằng ràng buộc

Để nhận diện tổ hợp không khả thi, hãy liệt kê các ràng buộc trước khi tạo toàn bộ bảng.

### Ràng buộc miền và kiểu dữ liệu

Ví dụ `account_status` chỉ nhận `ACTIVE`, `SUSPENDED` hoặc `CLOSED`. Giá trị `ACTIVE` và `CLOSED` cùng lúc không thể tồn tại trong một trường enum đơn trị. Nếu mô hình dùng nhiều cờ boolean, cần xác định có cho phép nhiều cờ cùng bật hay không.

### Ràng buộc loại trừ

Ví dụ một phương thức giao hàng chỉ được chọn một trong `PICKUP`, `STANDARD` hoặc `EXPRESS`. Nếu dữ liệu được biểu diễn bằng các boolean, tổ hợp nhiều phương thức cùng bật có thể không hợp lệ theo chính sách.

### Ràng buộc phụ thuộc

Ví dụ `child_count <= party_size`, `discount <= subtotal` hoặc `end_at > start_at`. Hãy biểu diễn thành điều kiện rõ ràng để kiểm tra tổ hợp.

### Ràng buộc trạng thái và sự kiện

Một sự kiện có thể chỉ hợp lệ trong một trạng thái. Ví dụ đơn hàng chỉ được hoàn tiền sau khi thanh toán thành công. Trong bảng quyết định, tổ hợp “trạng thái chưa thanh toán” và “hoàn tiền được chấp nhận” là không hợp lệ theo mô hình.

Tuy nhiên, sự kiện có thể đến trễ hoặc lặp từ một dịch vụ ngoài. Khi hệ thống có thể nhận sự kiện đó, cần test cách xử lý an toàn: từ chối, bỏ qua idempotent hoặc đưa vào hàng đợi điều tra theo hợp đồng.

### Ràng buộc thời gian

Ví dụ thời điểm bắt đầu phải trước thời điểm kết thúc; ngày giao hàng phải nằm trong thời hạn hợp đồng; thời điểm hết hạn phải sau thời điểm phát hành. Các tổ hợp vi phạm thứ tự thời gian không thuộc miền hợp lệ, nhưng có thể được gửi vào API và cần test từ chối.

## 10. Rút gọn bảng quyết định bằng don't care

Sau khi lập bảng đầy đủ và xác định hành động, có thể kết hợp các quy tắc chỉ khác nhau ở điều kiện không ảnh hưởng.

Ví dụ bảng tám tổ hợp của mã giảm giá có thể rút gọn thành:

| Điều kiện / hành động | R1 | R2 | R3 | R4 |
|---|:---:|:---:|:---:|:---:|
| Mã còn hiệu lực? | Không | Có | Có | Có |
| Khách đủ điều kiện? | — | Không | Có | Có |
| Đơn đạt ngưỡng? | — | — | Không | Có |
| Chấp nhận mã | Không | Không | Không | Có |
| Từ chối mã | Có | Có | Có | Không |

Diễn giải:

- R1: mã không hiệu lực, các điều kiện khác không ảnh hưởng.
- R2: mã còn hiệu lực nhưng khách không đủ điều kiện, giá trị đơn không ảnh hưởng.
- R3: mã còn hiệu lực, khách đủ điều kiện nhưng đơn chưa đạt ngưỡng.
- R4: cả ba điều kiện đều đạt, chấp nhận mã.

Bốn quy tắc này bao phủ tám tổ hợp nhị phân của mô hình đơn giản. Tuy nhiên, cách rút gọn chỉ đúng nếu đầu ra được xét là chấp nhận/từ chối và các thông báo hoặc tác động phụ không tạo ra khác biệt chưa được mô hình hóa.

### Khi không được gộp quy tắc

Không gộp hai quy tắc chỉ vì cùng hành động cuối nếu kết quả quan sát khác nhau. Ví dụ cả mã hết hạn và khách không đủ điều kiện đều bị từ chối, nhưng nếu mã lỗi khác nhau thì vẫn cần phân biệt quy tắc.

| Tình huống | Hành động | Mã lỗi |
|---|---|---|
| Mã hết hạn | Từ chối | `COUPON_EXPIRED` |
| Khách không đủ điều kiện | Từ chối | `CUSTOMER_NOT_ELIGIBLE` |

Nếu bảng kiểm tra cả hành động và mã lỗi, hai trường hợp không tương đương và không thể gộp thành một quy tắc chung mà mất thông tin lý do.

## 11. Xử lý tổ hợp không khả thi trong quá trình lập bảng

Một quy trình hợp lý là:

1. Liệt kê tất cả điều kiện và miền giá trị.
2. Tạo các tổ hợp ban đầu theo miền từng điều kiện.
3. Áp dụng các ràng buộc dữ liệu, nghiệp vụ, thời gian và trạng thái.
4. Đánh dấu tổ hợp không khả thi và ghi rõ ràng buộc vi phạm.
5. Tách các tổ hợp có thể được gửi vào hệ thống thành test âm validation nếu cần.
6. Với các tổ hợp khả thi, xác định hành động và kết quả mong đợi.
7. Rút gọn các quy tắc bằng don't care chỉ sau khi xác minh đầu ra không đổi.
8. Kiểm tra bảng đã bao phủ mọi tổ hợp khả thi và không có quy tắc xung đột.

Một bảng phân tích tổ hợp có thể có các cột:

| Combination ID | Điều kiện | Khả thi? | Căn cứ | Nhóm xử lý |
|---|---|---|---|---|
| C-01 | `party_size=2`, `child_count=1` | Có | Thỏa `child_count <= party_size` | Bảng nghiệp vụ hợp lệ |
| C-02 | `party_size=2`, `child_count=3` | Không trong miền hợp lệ | Vi phạm `child_count <= party_size` | Test âm validation |
| C-03 | `party_size=0`, `child_count=0` | Không trong miền hợp lệ | Vi phạm `party_size >= 1` | Test âm validation |

Không nhất thiết phải liệt kê mọi tổ hợp không thể biểu diễn ở tầng dữ liệu. Nhưng các ràng buộc quan trọng và cách chúng ảnh hưởng đến miền kiểm thử cần được ghi rõ.

## 12. Kiểm tra tính đầy đủ và nhất quán của bảng

Sau khi rút gọn, hãy xác minh bảng bằng các câu hỏi:

- Mọi tổ hợp khả thi trong phạm vi có được bao phủ bởi ít nhất một quy tắc không?
- Các quy tắc có chồng lấn theo cách tạo ra hai hành động mâu thuẫn không?
- Dấu `—` có thực sự không ảnh hưởng đến mọi đầu ra đang xét không?
- Tổ hợp không khả thi có căn cứ từ ràng buộc được xác nhận không?
- Những tổ hợp có thể gửi vào hệ thống nhưng không hợp lệ đã có test âm chưa?
- Các kết quả khác nhau như mã lỗi, thông báo và tác động phụ có được giữ riêng khi cần không?
- Có điều kiện nào bị bỏ khỏi bảng nhưng vẫn ảnh hưởng đến quyết định không?

### Quy tắc chồng lấn

Một quy tắc dùng don't care có thể bao phủ nhiều tổ hợp. Nếu hai quy tắc cùng bao phủ một tổ hợp nhưng yêu cầu hành động khác nhau, bảng đang mâu thuẫn hoặc thiếu quy tắc ưu tiên.

Ví dụ:

| Điều kiện / hành động | R1 | R2 |
|---|:---:|:---:|
| Mã còn hiệu lực? | Không | — |
| Khách đủ điều kiện? | — | Có |
| Chấp nhận mã | Không | Có |

R2 bao gồm cả trường hợp mã không hiệu lực và khách đủ điều kiện, nhưng R1 yêu cầu từ chối. Hai quy tắc chồng lấn và mâu thuẫn. Cần sửa R2 thành `Mã còn hiệu lực = Có` hoặc định nghĩa cơ chế ưu tiên rõ ràng.

### Quy tắc không được bao phủ

Nếu có một tổ hợp khả thi không khớp bất kỳ quy tắc nào, bảng có khoảng trống. Hãy bổ sung quy tắc hoặc xác định tổ hợp đó thực sự không khả thi bằng ràng buộc đã được phê duyệt.

Không được đánh dấu một tổ hợp là không khả thi chỉ để che lấp khoảng trống của bảng.

## 13. Chuyển bảng quyết định thành test case

Sau khi xác định quy tắc, mỗi quy tắc cần được liên kết với test case phù hợp. Nếu dùng don't care, có thể chọn một giá trị đại diện cho mỗi điều kiện không ảnh hưởng trong một lần chạy, nhưng nên cân nhắc thêm test để xác nhận tính không ảnh hưởng khi rủi ro cao.

Ví dụ R1: mã không hiệu lực, khách và giá trị đơn là don't care.

| Test ID | Mã còn hiệu lực | Khách đủ điều kiện | Đơn đạt ngưỡng | Expected |
|---|---|---|---|---|
| TC-DT-001 | Không | Có | Có | Từ chối mã |
| TC-DT-002 | Không | Không | Không | Từ chối mã |

TC-DT-001 và TC-DT-002 có thể giúp kiểm tra hai cấu hình khác nhau của điều kiện don't care. Nếu mục tiêu và rủi ro chỉ yêu cầu một đại diện, có thể chọn một test; nếu muốn chứng minh điều kiện thực sự không ảnh hưởng hoặc kiểm tra log/lý do, cần nhiều test hơn.

Với tổ hợp không khả thi, test case phải kiểm tra phản hồi từ chối và tác động phụ. Ví dụ:

| Thuộc tính | Giá trị |
|---|---|
| Test case ID | TC-DT-NEG-003 |
| Mục tiêu | Từ chối đặt chỗ có số trẻ vượt tổng số khách |
| Tiền điều kiện | Phòng tồn tại, khách có quyền đặt, dữ liệu khác hợp lệ |
| Đầu vào | `party_size = 2`, `child_count = 3` |
| Bước | Gửi yêu cầu tạo đặt chỗ |
| Kết quả mong đợi | Validation từ chối với lỗi ràng buộc số trẻ; không tạo đặt chỗ; sức chứa không thay đổi |
| Bằng chứng | Request/response, mã lỗi, truy vấn xác minh không có bản ghi và trạng thái sức chứa |

## 14. Khi nào cần mở rộng bảng và test?

Một bảng quyết định ban đầu có thể được mở rộng khi yêu cầu bổ sung đầu ra hoặc điều kiện mới.

Hãy xem xét mở rộng khi:

- Cần phân biệt mã lỗi hoặc thông báo theo nhiều nguyên nhân.
- Có hành động phụ khác nhau như ghi audit, gửi thông báo hoặc giữ tài nguyên.
- Một điều kiện được thêm vào làm thay đổi quyết định.
- Quy tắc ưu tiên giữa nhiều lỗi được thay đổi.
- Có trạng thái hoặc loại người dùng mới.
- Một giả định don't care bị bác bỏ bởi yêu cầu mới hoặc lỗi thực tế.
- Một tổ hợp trước đây được coi là không khả thi nay có thể xuất hiện do thay đổi mô hình.

Khi mở rộng, hãy rà soát lại cả các quy tắc đã rút gọn. Dấu `—` có thể không còn đúng nếu điều kiện mới làm giá trị đó ảnh hưởng đến kết quả.

## 15. Những sai lầm thường gặp

- **Đánh dấu don't care để giảm số cột:** không kiểm tra liệu hành động và đầu ra phụ có thực sự không đổi.
- **Nhầm don't care với chưa biết:** dùng `—` thay cho thiếu thông tin hoặc dữ liệu null.
- **Gộp quy tắc chỉ vì cùng chấp nhận/từ chối:** bỏ mất mã lỗi, thông báo hoặc tác động phụ khác nhau.
- **Gọi tổ hợp hiếm gặp là không khả thi:** không có căn cứ từ ràng buộc.
- **Loại bỏ test âm:** bỏ tổ hợp sai khỏi bảng hợp lệ rồi quên kiểm tra validation ở API.
- **Nhầm không thể biểu diễn với không được phép:** không phân biệt giới hạn cấu trúc và quy tắc nghiệp vụ.
- **Không kiểm tra quy tắc chồng lấn:** hai cột cùng áp dụng nhưng yêu cầu hành động trái ngược.
- **Để khoảng trống trong bảng:** tổ hợp khả thi không khớp quy tắc nào.
- **Không cập nhật giả định:** yêu cầu thay đổi nhưng dấu `—` và danh sách tổ hợp không khả thi vẫn giữ nguyên.

## 16. Checklist rà soát don't care và tổ hợp không khả thi

| Tiêu chí | Câu hỏi |
|---|---|
| Phạm vi đầu ra | Bảng đang kiểm tra quyết định, thông báo, mã lỗi hay cả tác động phụ? |
| Don't care | Đổi điều kiện Có/Không có giữ nguyên mọi đầu ra liên quan không? |
| Căn cứ | Có quy tắc hoặc bằng chứng hỗ trợ việc rút gọn không? |
| Ký hiệu | `—` có được định nghĩa nhất quán và không bị hiểu là null/unknown không? |
| Tính khả thi | Tổ hợp bị loại có vi phạm ràng buộc cụ thể nào không? |
| Ranh giới hệ thống | Tổ hợp không hợp lệ có thể được gửi qua API/import/tích hợp không? |
| Test âm | Các tổ hợp có thể gửi nhưng không được phép đã có test validation chưa? |
| Bao phủ | Mọi tổ hợp khả thi có khớp ít nhất một quy tắc không? |
| Xung đột | Có quy tắc chồng lấn tạo hành động mâu thuẫn không? |
| Truy vết | Ràng buộc, quy tắc, test case và kết quả có liên kết không? |
| Thay đổi | Có rà soát lại don't care khi thêm điều kiện hoặc hành động mới không? |

## 17. Quy trình thực hành

Khi lập hoặc rút gọn một bảng quyết định, hãy thực hiện theo trình tự:

1. Xác định mục tiêu và tất cả đầu ra cần kiểm tra.
2. Liệt kê điều kiện, giá trị có thể nhận và miền của từng điều kiện.
3. Tạo các tổ hợp ban đầu trong phạm vi mô hình.
4. Áp dụng ràng buộc để xác định tổ hợp khả thi và không khả thi.
5. Ghi căn cứ cho từng tổ hợp bị loại; tách trường hợp có thể gửi vào hệ thống thành test âm validation nếu cần.
6. Với các tổ hợp khả thi, xác định hành động và kết quả mong đợi.
7. Thử đổi từng điều kiện để xác minh nó có thật sự không ảnh hưởng trong từng quy tắc.
8. Dùng `—` để rút gọn chỉ khi mọi đầu ra trong phạm vi vẫn giữ nguyên.
9. Kiểm tra bảng không có khoảng trống, chồng lấn hoặc hành động mâu thuẫn.
10. Tạo test case đại diện, test âm và liên kết với yêu cầu, ràng buộc, rủi ro.
11. Rà soát lại khi quy tắc, mô hình dữ liệu hoặc hành động hệ thống thay đổi.

Don't care giúp rút gọn một quy tắc khi điều kiện không làm thay đổi kết quả; tổ hợp không khả thi được nhận diện nhờ ràng buộc và nằm ngoài miền tình huống hợp lệ. Phân biệt đúng hai khái niệm giúp bảng quyết định vừa gọn vừa không che mất lỗi validation, thông báo hoặc tác động phụ. Mỗi dấu gạch ngang cần có căn cứ về tính không ảnh hưởng, còn mỗi tổ hợp bị loại cần có căn cứ về tính không khả thi và cách xử lý kiểm thử phù hợp.
