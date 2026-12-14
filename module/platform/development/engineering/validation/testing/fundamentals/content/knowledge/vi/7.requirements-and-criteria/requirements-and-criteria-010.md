# Làm rõ yêu cầu trước khi tự suy đoán kết quả đúng

> **Chương: Yêu cầu và tiêu chí** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Người kiểm thử thường nhìn thấy một hành vi khác với điều mình mong đợi. Nhưng **mong đợi của tester chưa chắc là yêu cầu đã được thống nhất**. Nếu tự đoán quy tắc, viết assertion theo phỏng đoán rồi đánh dấu phần mềm pass hoặc fail, nhóm có thể tạo ra false alarm, bỏ sót lỗi thật hoặc buộc sản phẩm đi theo một chính sách chưa được phê duyệt. Bài học này trình bày cách làm rõ yêu cầu, xác định nguồn quyết định, xây dựng kết quả mong đợi có căn cứ và xử lý minh bạch khi chưa có đủ thông tin.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao không nên tự suy đoán expected result khi yêu cầu chưa rõ hoặc thiếu thông tin.
2. Phân biệt **kết quả mong đợi có căn cứ**, **giả định tạm thời**, **kỳ vọng cá nhân** và **hành vi hiện tại của hệ thống**.
3. Nhận diện nguồn thông tin có thẩm quyền, đặt câu hỏi làm rõ trung lập và ghi nhận quyết định có thể truy vết.
4. Chuyển câu trả lời nghiệp vụ thành yêu cầu và tiêu chí chấp nhận có thể kiểm thử.
5. Biết khi nào test có thể tiếp tục, khi nào phải đánh dấu **blocked / pending clarification**, và khi nào cần báo cáo rủi ro.
6. Cập nhật test case, dữ liệu, oracle và phạm vi hồi quy khi yêu cầu được làm rõ hoặc thay đổi.

## 2. Vì sao tester không nên tự đoán kết quả đúng?

Một test case cần ít nhất **điều kiện ban đầu, dữ liệu, hành động, kết quả mong đợi và cách quan sát kết quả thực tế**. Nếu kết quả mong đợi được tạo từ suy đoán, phép so sánh pass/fail không còn đáng tin cậy.

Ví dụ, yêu cầu chỉ ghi:

> “Áp dụng mã khuyến mãi hợp lệ cho đơn hàng.”

Người kiểm thử nhập hai mã giảm giá và thấy hệ thống chỉ áp dụng mã có mức giảm cao hơn. Có thể họ kết luận đây là lỗi vì cả hai mã đều hợp lệ. Nhưng nhóm nghiệp vụ có thể đã chủ ý quy định **mỗi đơn chỉ dùng một mã**. Ngược lại, hệ thống có thể áp dụng cả hai mã, dù chính sách yêu cầu chỉ dùng một. Nếu chưa làm rõ quy tắc, tester chưa có cơ sở để gọi một trong hai hành vi là đúng.

Việc tự đoán có thể gây ra bốn loại hậu quả:

- **Báo lỗi sai (false positive):** hệ thống bị báo defect dù đang thực hiện đúng chính sách đã được thống nhất ở nơi khác.
- **Bỏ sót lỗi (false negative):** tester chấp nhận hành vi sai vì nghĩ đó là cách hệ thống “thường làm”.
- **Test không ổn định:** các tester khác nhau viết expected result khác nhau cho cùng một tình huống.
- **Thay đổi sản phẩm ngoài thẩm quyền:** một assertion hoặc đề xuất sửa code vô tình biến giả định cá nhân thành chính sách nghiệp vụ.

**Nguyên tắc:** khi chưa biết điều gì đúng, hãy làm rõ **cơ sở để quyết định** trước khi kết luận pass/fail. Tester có trách nhiệm phát hiện khoảng trống và cung cấp tình huống cụ thể; người có thẩm quyền về nghiệp vụ/sản phẩm quyết định quy tắc cần áp dụng.

## 3. Phân biệt bốn thứ thường bị nhầm lẫn

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Expected result có căn cứ** | Kết quả được suy ra từ yêu cầu/tiêu chí đã phê duyệt, hợp đồng, quy tắc hoặc quyết định có thẩm quyền | Đơn từ 500.000 VND sau giảm giá được miễn phí giao hàng theo REQ-SHIP-01 |
| **Giả định (assumption)** | Cách hiểu tạm thời được nêu rõ để tiếp tục một phần công việc, chưa phải quyết định chính thức | Tạm giả định mã giảm giá không cộng dồn trong test khám phá; cần xác nhận trước khi chốt kết quả |
| **Kỳ vọng cá nhân** | Điều tester nghĩ là hợp lý dựa trên kinh nghiệm hoặc sở thích | “Hai mã hợp lệ thì chắc chắn phải được cộng cả hai” |
| **Hành vi hiện tại (actual behavior)** | Điều phần mềm thực sự làm trong lần chạy, ở phiên bản và môi trường cụ thể | API trả mức giảm 20.000 VND khi gửi hai mã |

Hành vi hiện tại không tự động trở thành expected result. Nếu hệ thống cũ luôn cộng dồn mã, điều đó **không chứng minh** chính sách mới phải cộng dồn. Tương tự, một giao diện hiển thị nút “Hủy” không chứng minh mọi vai trò đều có quyền hủy ở mọi trạng thái.

### 3.1. Ví dụ phân biệt expected và actual

Giả sử:

- **Yêu cầu đã duyệt:** “Người tạo có thể hủy lịch trước thời điểm bắt đầu.”
- **Tiền điều kiện:** lịch đã xác nhận, người gửi là người tạo, thời điểm hiện tại trước giờ bắt đầu.
- **Thao tác:** gửi yêu cầu hủy.
- **Expected result:** lịch chuyển sang trạng thái CANCELLED và không còn chặn khoảng thời gian đó.
- **Actual result:** API trả HTTP 200 nhưng lịch vẫn ở CONFIRMED.

Ở đây có cơ sở để ghi nhận failure so với yêu cầu. Nhưng nếu yêu cầu chỉ nói “có thể hủy” mà chưa định nghĩa ai được hủy, thời điểm nào và trạng thái nào, tester không thể tự suy ra rằng người không tạo lịch cũng phải hủy được. Phải làm rõ phần thiếu trước khi tạo kết luận.

## 4. Tìm đúng nguồn để xác định kết quả mong đợi

Kết quả đúng nên dựa trên **nguồn thông tin được dự án công nhận**. Tùy tổ chức, nguồn có thể gồm:

- Yêu cầu đã được phê duyệt và có phiên bản.
- Tiêu chí chấp nhận gắn với user story hoặc yêu cầu.
- Quy tắc nghiệp vụ/chính sách do người có thẩm quyền xác nhận.
- Hợp đồng API, schema, đặc tả giao tiếp và quy ước lỗi.
- Thiết kế đã duyệt, mô hình trạng thái hoặc quyết định kiến trúc.
- Quy định pháp lý, bảo mật, quyền riêng tư và tiêu chuẩn bắt buộc áp dụng.
- Quyết định làm rõ yêu cầu được lưu trong hệ thống quản lý công việc.

Không phải tài liệu nào có chữ ký hay ngày cập nhật mới nhất cũng tự động là nguồn chuẩn cho mọi nội dung. Cần hiểu **quy trình quản lý yêu cầu của dự án**: ai phê duyệt, tài liệu nào là bản có hiệu lực, quyết định nào thay thế quyết định cũ và phạm vi áp dụng ra sao.

| Nguồn được tìm thấy | Có thể dùng làm căn cứ khi nào? | Cần xác minh gì? |
| --- | --- | --- |
| Yêu cầu/acceptance criteria | Được phê duyệt và còn hiệu lực | ID, phiên bản, phạm vi và người duyệt |
| Tài liệu API | Là hợp đồng hiện hành giữa các thành phần | Phiên bản API, schema, mã lỗi, quy tắc tương thích |
| Quyết định trong ticket/biên bản | Đã có người có thẩm quyền xác nhận và có thể truy vết | Người quyết định, ngày hiệu lực, yêu cầu bị ảnh hưởng |
| Hướng dẫn người dùng | Mô tả hành vi đã phát hành hoặc quy trình vận hành | Có đồng bộ với phiên bản phần mềm đang test không? |
| Hệ thống cũ | Cung cấp manh mối về hành vi lịch sử | Có chính sách nào yêu cầu giữ hoặc thay đổi hành vi đó không? |
| Quan sát từ UI/API | Bằng chứng về actual behavior | Có đúng build, dữ liệu, quyền và môi trường không? |
| Kinh nghiệm cá nhân | Gợi ý câu hỏi và rủi ro cần xem xét | Không tự biến thành chính sách đã duyệt |

**Nếu hai nguồn có thẩm quyền mâu thuẫn**, không tự chọn nguồn mình thích. Hãy ghi rõ nội dung xung đột, phạm vi và tình huống tạo ra hai kết quả khác nhau; chuyển tới người chịu trách nhiệm quản lý yêu cầu để quyết định.

## 5. Quy trình làm rõ trước khi viết expected result

Một quy trình thực hành gồm tám bước:

```mermaid
flowchart TD
    A["Đọc yêu cầu và xác định tình huống test"] --> B["Tìm nguồn chuẩn, phiên bản, tiêu chí liên quan"]
    B --> C{"Đã đủ căn cứ xác định expected result?"}
    C -->|"Có"| D["Viết tiền điều kiện, dữ liệu, hành động và oracle"]
    C -->|"Chưa"| E["Mô tả khoảng trống bằng ví dụ phân biệt"]
    E --> F["Đặt câu hỏi cho người có thẩm quyền"]
    F --> G["Ghi quyết định, phạm vi và ngày hiệu lực"]
    G --> H["Cập nhật yêu cầu và test case"]
    H --> D
    D --> I["Thực thi, đối chiếu actual, ghi bằng chứng"]
```

### Bước 1 — Nêu chính xác điều đang cần biết

Tránh ghi “Yêu cầu chưa rõ” chung chung. Hãy xác định phần nào chưa đủ:

- Điều kiện đầu vào hoặc tiền điều kiện?
- Vai trò/người được phép?
- Biên số học, đơn vị, thời điểm hay múi giờ?
- Quy tắc ưu tiên khi nhiều điều kiện cùng đúng?
- Hành vi khi lỗi, timeout, retry hoặc dữ liệu không tìm thấy?
- Trạng thái cuối và tác động phụ?
- Mục tiêu hiệu năng, khả dụng hoặc chất lượng cần đo?

Ví dụ: “Chưa rõ **hai mã khuyến mãi hợp lệ có được cộng dồn hay không**; hiện tại không thể viết expected discount cho đơn có hai mã.”

### Bước 2 — Kiểm tra những gì đã được quyết định

Tìm yêu cầu liên quan, tiêu chí chấp nhận, quy tắc nghiệp vụ, hợp đồng API và quyết định thay đổi trong phạm vi dự án được phép truy cập. Đừng hỏi lại một điều đã có quyết định rõ ràng. Khi tìm thấy, kiểm tra **phiên bản, ngày hiệu lực và điều kiện áp dụng**.

### Bước 3 — Tạo tình huống phân biệt

Một câu hỏi tốt phải cho thấy vì sao câu trả lời làm thay đổi test hoặc hành vi. Ví dụ:

> Đơn có hai mã A và B, mỗi mã hợp lệ và có thể giảm 10.000 VND. Hệ thống cần áp dụng cả hai để giảm 20.000 VND, chỉ áp dụng một mã, hay từ chối khi có hai mã? Nếu chỉ một mã, chọn theo thứ tự nhập, mức giảm cao nhất hay ưu tiên do chính sách quy định?

Tình huống cụ thể giúp người quyết định thấy tác động thay vì chỉ trả lời “có/không” một cách thiếu ngữ cảnh.

### Bước 4 — Đặt câu hỏi trung lập, không dẫn dắt

Trình bày các phương án có thể xảy ra và hệ quả. Không viết “Em nghĩ phải cộng dồn, anh/chị xác nhận nhé?” vì câu này dẫn dắt và dễ biến ý kiến của tester thành mặc định.

### Bước 5 — Xác định người có thẩm quyền

Tùy nội dung, người trả lời có thể là chủ sản phẩm, chủ quy trình nghiệp vụ, chủ sở hữu dữ liệu, kiến trúc sư, bảo mật, vận hành hoặc người chịu trách nhiệm hợp đồng. Tester có thể tư vấn rủi ro và tính khả thi, nhưng không nên tự quyết chính sách giá, quyền truy cập hoặc quy tắc tuân thủ.

### Bước 6 — Ghi nhận quyết định

Ghi câu trả lời, người quyết định, ngày, phạm vi, phiên bản có hiệu lực, lý do và những yêu cầu/test bị ảnh hưởng. Nếu câu trả lời chỉ qua trao đổi miệng, cần đưa vào nơi lưu quyết định được dự án công nhận.

### Bước 7 — Chuyển quyết định thành yêu cầu kiểm chứng được

Viết lại bằng điều kiện cụ thể, hành vi, kết quả và ngoại lệ. Nếu câu trả lời tạo thêm quy tắc, gắn ID hoặc liên kết với yêu cầu đã có; tránh chỉ sửa test mà không cập nhật test basis.

### Bước 8 — Cập nhật và thực thi test

Cập nhật test case, dữ liệu, test oracle, ma trận truy vết và regression suite. Chạy trên phiên bản đã chứa thay đổi; ghi kết quả theo build và môi trường. Nếu phần khác chưa được làm rõ, giữ trạng thái riêng cho phần đó thay vì đánh đồng cả tính năng là pass.

## 6. Ví dụ xuyên suốt: chính sách cộng dồn mã giảm giá

Giả sử một cửa hàng trực tuyến có chức năng nhập mã khuyến mãi tại trang thanh toán. Yêu cầu ban đầu:

> **REQ-PROMO-01:** Hệ thống cho phép khách hàng áp dụng mã khuyến mãi hợp lệ để giảm giá đơn hàng.

Câu này chưa trả lời có được nhập nhiều mã hay không, mã được áp dụng cho mặt hàng nào, cách tính phần trăm, thứ tự giảm, giới hạn tối đa và thời điểm kiểm tra hiệu lực.

### 6.1. Tester gặp một hành vi nhưng chưa thể kết luận

Dữ liệu thử:

| Dữ liệu | Giá trị giả định |
| --- | ---: |
| Tổng tiền hàng trước giảm | 200.000 VND |
| Mã A | Giảm cố định 10.000 VND |
| Mã B | Giảm cố định 20.000 VND |
| Hai mã | Cùng được đánh dấu hợp lệ trong dữ liệu test |

Actual behavior ở build đang kiểm tra: khi nhập A rồi B, giao diện chỉ giữ mã B và tổng giảm là 20.000 VND.

Có ít nhất ba cách hiểu:

1. **Cộng dồn:** cả A và B được áp dụng, tổng giảm 30.000 VND.
2. **Chỉ một mã:** hệ thống áp dụng một mã, nhưng cần quy tắc chọn mã.
3. **Từ chối nhiều mã:** người dùng phải chọn một mã duy nhất; khi nhập mã thứ hai, hệ thống báo không hỗ trợ cộng dồn.

Không thể kết luận actual 20.000 VND là đúng hoặc sai chỉ từ câu REQ-PROMO-01. “Hợp lệ” có thể có nghĩa mã dùng được riêng lẻ, không có nghĩa chúng có thể kết hợp với nhau.

### 6.2. Viết câu hỏi làm rõ

Một yêu cầu làm rõ tốt có thể là:

> **Tình huống:** Đơn hàng đủ điều kiện, tổng trước giảm 200.000 VND. Mã A giảm 10.000 VND và mã B giảm 20.000 VND; cả hai còn hiệu lực và đều áp dụng cho các sản phẩm trong đơn.  
> **Cần quyết định:** Đơn có được áp dụng cả hai mã không? Nếu không, hành vi khi nhập mã thứ hai là giữ mã trước, thay bằng mã mới hay từ chối? Nếu chỉ dùng một mã, quy tắc chọn mã là gì?  
> **Tác động:** Kết quả này quyết định expected total, thông báo UI, phản hồi API, test hồi quy và nội dung hướng dẫn khuyến mãi.

Câu hỏi tiếp theo cần làm rõ:

- Mã phần trăm tính trên tổng trước hay sau mã giảm cố định?
- Có giới hạn tổng tiền giảm hoặc mức giá tối thiểu không?
- Phí giao hàng/thuế có nằm trong cơ sở tính không?
- Mã hết hạn giữa lúc nhập và xác nhận đơn thì xử lý ra sao?
- Nếu một mã chỉ áp dụng cho một số sản phẩm trong giỏ, hệ thống phân bổ giảm giá thế nào?

Không cần hỏi mọi câu trong một lần nếu chúng không liên quan tới phạm vi đang kiểm thử. Hãy ưu tiên các câu trả lời **thay đổi kết quả mong đợi hoặc rủi ro bàn giao**.

### 6.3. Ghi nhận câu trả lời có thẩm quyền

Giả sử chủ sản phẩm quyết định (minh họa):

- Mỗi đơn chỉ áp dụng **một mã khuyến mãi**.
- Khi người dùng nhập mã thứ hai hợp lệ, hệ thống **thay mã đang áp dụng bằng mã mới** sau khi xác nhận mã mới hợp lệ.
- Nếu mã mới không hợp lệ, **giữ nguyên mã đang áp dụng** và hiển thị lý do từ chối mã mới.
- Mức giảm được tính trên **tổng tiền sản phẩm đủ điều kiện trước phí giao hàng và thuế**, theo quy tắc làm tròn VND đã được xác định riêng.

Đây là **quyết định giả định trong ví dụ học tập**. Trong dự án thực, người kiểm thử phải ghi lại quyết định thật từ người được giao thẩm quyền; không sao chép chính sách minh họa này thành quy tắc mặc định.

### 6.4. Chuyển thành tiêu chí chấp nhận

| ID | Điều kiện | Hành vi mong đợi |
| --- | --- | --- |
| AC-PROMO-01 | Đơn đủ điều kiện, nhập mã A hợp lệ | Áp dụng A và hiển thị mức giảm theo chính sách |
| AC-PROMO-02 | A đang áp dụng, nhập B hợp lệ | Thay A bằng B; không cộng dồn |
| AC-PROMO-03 | A đang áp dụng, nhập B không hợp lệ | Giữ A, thông báo B không được áp dụng |
| AC-PROMO-04 | A hết hạn trước khi xác nhận đơn | Không chốt đơn với mức giảm từ A; hiển thị lý do theo hợp đồng |
| AC-PROMO-05 | Hai request áp mã được gửi đồng thời | Kết quả cuối tuân theo quy tắc đồng bộ đã định nghĩa; không lưu tổng giảm không hợp lệ |

AC-PROMO-05 vẫn cần làm rõ thêm **quy tắc khi hai thao tác cạnh tranh** (ví dụ thao tác cuối theo thời điểm máy chủ hay có version check). Không nên viết expected result chi tiết cho cuộc đua nếu chưa có quyết định hoặc thiết kế được duyệt.

## 7. Cấu trúc một câu hỏi làm rõ hữu ích

Một câu hỏi nên ngắn gọn nhưng đủ thông tin để người nhận ra quyết định. Có thể dùng cấu trúc:

1. **Nguồn:** yêu cầu/tài liệu/tiêu chí đang đề cập.
2. **Điểm chưa rõ:** cụ thể từ ngữ hoặc điều kiện còn thiếu.
3. **Tình huống:** dữ liệu, vai trò, trạng thái và thời điểm.
4. **Các phương án:** hai hoặc nhiều cách hiểu hợp lý, nếu có.
5. **Tác động:** expected result, test, code, dữ liệu hoặc rủi ro nào bị ảnh hưởng.
6. **Người cần quyết định và thời hạn:** ai phê duyệt, cần quyết định trước mốc nào.

### 7.1. Mẫu ghi nhận làm rõ

| Trường | Nội dung cần ghi |
| --- | --- |
| Clarification ID | Mã duy nhất, ví dụ CLARIFY-PROMO-04 |
| Requirement ID/version | Yêu cầu và phiên bản liên quan |
| Loại vấn đề | Mơ hồ / thiếu điều kiện / mâu thuẫn / chưa có oracle / chưa xác nhận nhu cầu |
| Mô tả khoảng trống | Điều gì chưa thể xác định? |
| Tình huống phân biệt | Đầu vào, trạng thái, vai trò, thời điểm cụ thể |
| Các cách hiểu | Phương án A/B/C và kết quả khác nhau |
| Tác động | Test nào blocked, thành phần nào bị ảnh hưởng, rủi ro gì |
| Người quyết định | Vai trò/người sở hữu nghiệp vụ hoặc quy tắc |
| Quyết định | Nội dung chính xác được phê duyệt |
| Hiệu lực | Ngày, phiên bản, phạm vi áp dụng |
| Hiện vật cần cập nhật | Requirement, acceptance criteria, API, UI copy, test case, tài liệu |
| Trạng thái | Open / Answered / Rejected / Superseded / Verified |

Không cần tạo một bản ghi dài cho mọi câu hỏi nhỏ. Nhưng những quyết định thay đổi kết quả nghiệp vụ, bảo mật, thanh toán hoặc dữ liệu phải **đủ dấu vết để người khác hiểu vì sao test kỳ vọng kết quả đó**.

### 7.2. Cách hỏi không dẫn dắt

| Cách hỏi kém | Vì sao không tốt? | Cách hỏi rõ và trung lập hơn |
| --- | --- | --- |
| “Chắc mã giảm giá phải cộng dồn đúng không?” | Áp đặt ý kiến tester | “Khi đơn có hai mã đều hợp lệ, chính sách cho cộng dồn, thay mã hay từ chối mã thứ hai?” |
| “Hệ thống chậm quá, cần dưới 1 giây phải không?” | Tự đưa ngưỡng chưa được phê duyệt | “Mục tiêu thời gian phản hồi là bao nhiêu, đo tại API hay giao diện, với tải và dữ liệu nào?” |
| “Người dùng không có quyền thì chắc trả 403?” | Tự quyết mã lỗi có thể khác hợp đồng | “Hợp đồng yêu cầu mã trạng thái và nội dung phản hồi nào cho vai trò không đủ quyền?” |
| “Đơn đúng 500.000 được miễn phí chứ?” | Câu hỏi đóng có thể che mất cơ sở tính | “Ngưỡng áp dụng trên tổng trước hay sau giảm/thuế, và có bao gồm đúng 500.000 không?” |
| “Có thể bỏ qua trường hợp này không?” | Không mô tả tác động/rủi ro | “Trường hợp này xảy ra khi nào, tác động nếu không xử lý là gì, và ai chấp nhận rủi ro?” |

## 8. Chuyển câu trả lời thành test oracle

**Test oracle** là căn cứ xác định kết quả nào được chấp nhận. Oracle có thể là giá trị cụ thể, quy tắc, bất biến, hợp đồng giao tiếp hoặc đánh giá của chuyên gia. Để dùng được, nó cần gắn với yêu cầu và điều kiện test.

Một test case hoàn chỉnh thường có:

| Thành phần | Câu hỏi |
| --- | --- |
| **Test ID / Requirement ID** | Test này chứng minh yêu cầu nào? |
| **Mục tiêu** | Rủi ro hoặc hành vi nào đang được kiểm tra? |
| **Tiền điều kiện** | Tài khoản, trạng thái, cấu hình và dữ liệu ban đầu ra sao? |
| **Dữ liệu** | Giá trị cụ thể, đơn vị, định dạng, trạng thái hiệu lực? |
| **Bước thực hiện** | Hành động theo thứ tự nào? |
| **Expected result / oracle** | Theo yêu cầu đã duyệt, hệ thống phải làm gì? |
| **Actual result** | Lần chạy thực tế đã quan sát điều gì? |
| **Bằng chứng** | Log, response, bản ghi, ảnh chụp, trace, thời điểm, build? |

### 8.1. Ví dụ Given–When–Then

Sau khi chính sách mã giảm giá ở mục 6 đã được phê duyệt:

```gherkin
Feature: Chỉ áp dụng một mã khuyến mãi cho mỗi đơn

  Scenario: Mã hợp lệ mới thay thế mã đang áp dụng
    Given đơn hàng có tổng tiền sản phẩm đủ điều kiện là 200000 VND
    And mã A hợp lệ và đang được áp dụng với mức giảm 10000 VND
    And mã B hợp lệ với mức giảm 20000 VND
    When khách hàng nhập mã B và xác nhận áp dụng
    Then mã đang áp dụng là B
    And mức giảm của đơn là 20000 VND
    And mức giảm của A không còn được tính

  Scenario: Mã mới không hợp lệ không xóa mã đang áp dụng
    Given mã A hợp lệ đang được áp dụng
    And mã B đã hết hạn
    When khách hàng nhập mã B
    Then hệ thống từ chối B và hiển thị lý do phù hợp
    And mã A vẫn được áp dụng với mức giảm cũ
```

Điều kiện về thời điểm hết hạn, đơn vị tiền và quy tắc làm tròn phải được định nghĩa trong test fixture. Nếu chưa có quyết định về cách làm tròn, đừng tự chọn expected total cho một tình huống có số lẻ.

### 8.2. Assertion phải kiểm tra đúng hậu điều kiện

Giả sử API trả HTTP 200 sau khi thay mã:

```python
# Assertion quá yếu: chỉ chứng minh request được phản hồi
assert response.status_code == 200

# Assertion nghiệp vụ: cần kiểm tra theo hợp đồng API và dữ liệu đơn
assert response.json()["applied_promo_code"] == "B"
assert response.json()["discount_vnd"] == 20_000
assert order_record.applied_promo_code == "B"
assert order_record.discount_vnd == 20_000
```

Đoạn mã là ví dụ khái niệm; tên trường và cách truy cập dữ liệu cần khớp hợp đồng thật. Một phản hồi thành công không tự chứng minh dữ liệu được lưu đúng. Ngược lại, nếu API được thiết kế bất đồng bộ, cần làm rõ thời điểm kiểm tra dữ liệu thay vì assert quá sớm.

## 9. Khi nào test bị blocked và khi nào có thể tiếp tục?

Không phải mọi câu hỏi chưa trả lời đều buộc dừng toàn bộ kiểm thử. Cần xem **phần nào bị ảnh hưởng** và liệu có một expected result độc lập, có căn cứ cho phần còn lại hay không.

| Tình huống | Trạng thái test phù hợp | Cách xử lý |
| --- | --- | --- |
| Quy tắc và oracle đã được phê duyệt, dữ liệu/môi trường sẵn sàng | **Ready / Executed / Pass / Fail** | Chạy và ghi bằng chứng |
| Chưa rõ chính sách cộng dồn mã, test nhắm vào tổng giảm khi có hai mã | **Blocked / Pending clarification** | Hỏi chủ sở hữu chính sách; chưa kết luận pass/fail |
| Chưa rõ cộng dồn mã, nhưng test đăng nhập không có liên quan vẫn có oracle rõ | **Có thể tiếp tục phần độc lập** | Chạy test đăng nhập; giữ test mã giảm ở trạng thái blocked |
| Yêu cầu hiệu năng chưa có ngưỡng, nhưng đã có test chức năng độc lập | **Tách phạm vi** | Chạy chức năng; không kết luận hiệu năng pass/fail |
| Nguồn yêu cầu mâu thuẫn về quyền truy cập dữ liệu | **Blocked và nâng mức ưu tiên** | Xin quyết định từ người sở hữu chính sách; không tự chọn quyền rộng hơn |
| Quyết định đã có nhưng test chưa cập nhật | **Chờ cập nhật test basis** | Sửa expected result, review rồi mới chạy lại |
| Người quyết định chấp nhận giả định tạm thời cho một đợt thử nghiệm | **Provisional / Assumption-based** theo quy ước dự án | Gắn nhãn, phạm vi, hạn dùng và người phê duyệt; không trình bày như yêu cầu lâu dài |

**Blocked không có nghĩa là tester thất bại.** Đó là trạng thái trung thực cho biết phép thử chưa có điều kiện để đưa ra kết luận. Không nên ghi pass để đạt tiến độ, cũng không nên tạo defect chỉ vì actual khác một kỳ vọng chưa được phê duyệt.

### 9.1. Khi nào có thể dùng giả định tạm thời?

Giả định có thể hữu ích cho:

- Chuẩn bị dữ liệu hoặc nguyên mẫu để thảo luận.
- Thực hiện test khám phá nhằm tìm thêm rủi ro.
- Kiểm tra một phần độc lập của chức năng.
- Lập ước lượng hoặc đánh giá phương án trước khi chốt thiết kế.

Chỉ dùng giả định làm căn cứ test kết luận khi dự án cho phép và **người có thẩm quyền đã chấp thuận rõ ràng**. Cần ghi:

1. Giả định chính xác là gì.
2. Ai phê duyệt và vì sao.
3. Phạm vi, phiên bản và thời hạn áp dụng.
4. Rủi ro nếu giả định sai.
5. Cách thay đổi test và dữ liệu khi có quyết định chính thức.

Ví dụ: “Để thử UI trong bản prototype, tạm giả định nhập mã thứ hai thay mã thứ nhất. Đây chưa phải chính sách phát hành; cần chủ sản phẩm phê duyệt trước khi chốt acceptance criteria.” Cách ghi này tránh việc giả định bị quên và tồn tại như một yêu cầu ngầm.

## 10. Ưu tiên câu hỏi theo rủi ro

Nếu mỗi câu hỏi đều được xem như blocker nghiêm trọng, nhóm có thể tốn thời gian vào chi tiết nhỏ trong khi rủi ro lớn chưa được giải quyết. Ngược lại, bỏ qua một câu hỏi về tiền hoặc quyền truy cập có thể tạo hậu quả nghiêm trọng.

Có thể đánh giá sơ bộ theo:

- **Tác động:** nếu hiểu sai, có thể gây mất tiền, lộ dữ liệu, mất dữ liệu, gián đoạn, sai nghiệp vụ hay chỉ khác cách hiển thị?
- **Khả năng xảy ra:** tình huống có phổ biến, dễ kích hoạt hoặc nằm trong luồng chính không?
- **Khả năng phát hiện/khôi phục:** nếu lỗi xảy ra, hệ thống hoặc vận hành có nhận biết và khắc phục được không?
- **Phạm vi ảnh hưởng:** bao nhiêu người dùng, vai trò, dịch vụ, phiên bản hoặc giao dịch bị tác động?

Ví dụ phân loại ưu tiên:

| Câu hỏi chưa rõ | Tác động tiềm tàng | Ưu tiên làm rõ minh họa |
| --- | --- | --- |
| Người chưa đăng nhập có xem được dữ liệu đơn không? | Rò rỉ thông tin cá nhân | Rất cao |
| Hai mã giảm giá có cộng dồn không? | Sai số tiền, tranh chấp thanh toán | Cao |
| Đơn đúng ngưỡng 500.000 có được miễn phí không? | Tính sai phí cho nhóm đơn tại biên | Cao |
| Tên nút dùng “Lưu” hay “Xác nhận”? | Nhầm thao tác hoặc giảm khả dụng, tùy ngữ cảnh | Trung bình, cần validation |
| Khoảng cách giữa hai biểu tượng là 12 hay 16 px? | Ảnh hưởng hiển thị/khả năng tiếp cận theo thiết kế | Theo mức ảnh hưởng và chuẩn giao diện |

Đây là ví dụ định tính, không phải thang điểm chuẩn. Nếu một chi tiết giao diện vi phạm yêu cầu tiếp cận hoặc làm người dùng không thể hoàn thành tác vụ, mức ưu tiên có thể cao hơn.

## 11. Vai trò và trách nhiệm khi làm rõ yêu cầu

Tester là người thường xuyên phát hiện các trường hợp mà yêu cầu chưa trả lời. Tuy nhiên, **người phát hiện câu hỏi không nhất thiết là người có quyền quyết định**.

| Vai trò | Trách nhiệm điển hình |
| --- | --- |
| **Tester / QA** | Tạo tình huống phân biệt, nêu tác động tới test/oracle, ghi câu hỏi, cập nhật test sau quyết định và báo rủi ro |
| **Product owner / chủ sản phẩm** | Ưu tiên nhu cầu, phạm vi, tiêu chí chấp nhận và quyết định hành vi sản phẩm |
| **Chủ quy trình nghiệp vụ** | Xác nhận chính sách, ngoại lệ, dữ liệu và cách xử lý nghiệp vụ |
| **Developer / kiến trúc sư** | Phân tích tính khả thi, tác động kỹ thuật, ranh giới thành phần và đề xuất giải pháp |
| **Security / privacy / compliance** | Xác nhận ràng buộc quyền, bảo vệ dữ liệu, tuân thủ khi liên quan |
| **UX / nghiên cứu người dùng** | Cung cấp bằng chứng về ngữ cảnh, khả năng hiểu và hoàn thành nhiệm vụ |

Một cuộc trao đổi hiệu quả có thể cần nhiều vai trò cùng tham gia. Ví dụ, chính sách “cho nhân viên xem đơn bằng số điện thoại” cần nghiệp vụ xác nhận mục tiêu, bảo mật xác nhận điều kiện truy cập và kỹ thuật đánh giá cách thực hiện. Tester ghi lại quyết định và chuyển chúng thành test; không tự kết luận rằng “tiện cho CSKH” là đủ để cho phép truy cập dữ liệu.

## 12. Khi yêu cầu được làm rõ hoặc thay đổi, phải cập nhật những gì?

Một câu trả lời trong buổi họp có thể làm thay đổi nhiều hiện vật. Nếu chỉ sửa expected result trong một test, các tài liệu khác có thể tiếp tục mô tả quy tắc cũ.

Quy trình cập nhật nên xem xét:

1. **Requirement:** sửa nội dung, ID/phiên bản, phạm vi và ngày hiệu lực.
2. **Acceptance criteria:** thêm hoặc thay tiêu chí, bao gồm biên và ngoại lệ.
3. **Test cases/oracles:** sửa dữ liệu, bước, expected result, assertion và liên kết yêu cầu.
4. **Test data/environment:** chuẩn bị dữ liệu phản ánh quy tắc mới, cấu hình tương ứng.
5. **Code/design/API:** đánh giá thay đổi hiện thực, schema, phản hồi và tích hợp.
6. **Regression scope:** tìm các test và tính năng bị ảnh hưởng bởi quy tắc mới.
7. **User documentation/operations:** cập nhật hướng dẫn, thông báo và cách hỗ trợ.
8. **Release evidence:** gắn kết quả test với build chứa thay đổi và ghi rủi ro còn lại.

### 12.1. Ví dụ thay đổi chính sách

Ban đầu chủ sản phẩm phê duyệt “mỗi đơn chỉ áp dụng một mã”. Sau một phiên bản, chính sách thay đổi thành “một mã giảm giá sản phẩm và một mã miễn phí vận chuyển có thể cùng áp dụng”.

Đây không chỉ là đổi assertion:

- Cần định nghĩa **nhóm mã** và điều kiện kết hợp.
- Làm rõ thứ tự tính, cơ sở tính và giới hạn giảm.
- Cập nhật yêu cầu, tiêu chí, API/UI và thông báo.
- Thêm test cho hai nhóm mã hợp lệ, hai mã cùng nhóm, mã không tương thích và mã hết hạn.
- Kiểm tra dữ liệu đơn đã lưu, hoàn tiền/hủy đơn và các luồng tích hợp liên quan.
- Chạy regression trên đúng build, lưu bằng chứng.

Nếu test cũ tiếp tục kỳ vọng “không bao giờ cộng dồn” sau khi chính sách đã đổi, test đó trở thành lỗi thời. Nếu tester tự đổi test trước khi quyết định được phê duyệt, test có thể hợp thức hóa một chính sách chưa có thẩm quyền.

### 12.2. Phân tích tác động hai chiều

- **Từ yêu cầu thay đổi:** những test, API, màn hình, dữ liệu và tài liệu nào bị ảnh hưởng?
- **Từ test bị ảnh hưởng:** nó đang chứng minh quy tắc nào, có test khác nào cùng bảo vệ rủi ro không?
- **Từ defect:** nguyên nhân là hiện thực sai, yêu cầu sai/thiếu, dữ liệu sai hay oracle chưa đúng?

Truy vết tốt giúp thay đổi có kiểm soát và hạn chế regression do chỉ sửa một phần.

## 13. Báo cáo vấn đề yêu cầu sao cho người khác hành động được

Thay vì ghi “Không rõ, hỏi BA”, hãy mô tả đủ để người nhận ra quyết định:

**Ví dụ báo cáo:**

> **CLARIFY-PROMO-04 — Chưa xác định quy tắc khi đơn có hai mã hợp lệ**  
> **Yêu cầu:** REQ-PROMO-01, phiên bản đang kiểm tra.  
> **Tình huống:** Đơn đủ điều kiện 200.000 VND; mã A giảm 10.000 VND và mã B giảm 20.000 VND; cả hai hợp lệ độc lập.  
> **Khoảng trống:** Yêu cầu chưa nói mã có được cộng dồn hay không, và nếu không thì chọn mã theo quy tắc nào.  
> **Các cách hiểu:** (A) cộng dồn; (B) chỉ một mã và thay bằng mã mới; (C) từ chối mã thứ hai.  
> **Tác động:** Chưa thể xác định expected discount, tổng đơn, assertion API và nội dung UI cho tình huống hai mã.  
> **Cần quyết định:** Chủ sản phẩm/nghiệp vụ xác nhận chính sách; nếu có giới hạn pháp lý/khuyến mãi, mời chủ sở hữu quy tắc tham gia.  
> **Trạng thái test:** Test áp dụng một mã vẫn có thể chạy; test hai mã ở trạng thái blocked/pending clarification.  
> **Bằng chứng hiện có:** Actual behavior của build thử chỉ ghi nhận để tham khảo, không dùng làm expected result.

Báo cáo như vậy giúp người quyết định biết chính xác **câu hỏi, tác động, phương án và phạm vi bị chặn**. Nó cũng giúp quản lý tiến độ phân biệt test đã chạy, test chưa chạy và test chưa thể kết luận.

## 14. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — Không suy diễn từ giao diện

Một trang quản lý đơn hiển thị nút “Hủy”. Yêu cầu chỉ ghi: “Nhân viên có thể hủy đơn.”

**Câu hỏi:** Có thể kết luận mọi nhân viên đều hủy được mọi đơn không? Cần làm rõ gì?

**Đáp án gợi ý:** Không. Cần biết vai trò nào, phạm vi đơn nào, trạng thái nào, hạn hủy, tác động hoàn tiền/tồn kho/thông báo, hành vi với request lặp và quyền ở API. Nút hiển thị không phải bằng chứng rằng server cho phép mọi vai trò.

### Bài tập 2 — Viết câu hỏi làm rõ

Yêu cầu: “Đơn lớn được miễn phí giao hàng.”

**Nhiệm vụ:** Nêu ít nhất bốn thông tin cần xác nhận và viết một câu hỏi có tình huống phân biệt.

**Đáp án gợi ý:** Cần xác nhận ngưỡng tiền, đơn vị, phép so sánh có bao gồm biên, tổng trước/sau giảm, loại giao hàng, khu vực, thuế/phí và thời điểm tính. Câu hỏi: “Đơn nội địa có tổng hàng trước giảm 520.000 VND, mã giảm 20.001 VND nên còn 499.999 VND, có được miễn phí không? Ngưỡng áp dụng trên tổng nào và đúng bằng ngưỡng có được tính không?”

### Bài tập 3 — Xác định expected result có căn cứ

Yêu cầu đã duyệt quy định “mã giảm giá hết hạn không được áp dụng”. Tester nhập mã hết hạn, UI vẫn hiển thị mức giảm nhưng API từ chối khi xác nhận đơn.

**Câu hỏi:** Có thể gọi đây là pass vì API bảo vệ giao dịch không?

**Đáp án gợi ý:** Chưa thể kết luận toàn luồng pass. Nếu tiêu chí yêu cầu mã hết hạn không được áp dụng và UI phải phản ánh trạng thái, việc UI hiển thị mức giảm có thể là failure dù API không chốt đơn. Cần kiểm tra tiêu chí về giao diện, dữ liệu tạm tính và hành vi khi xác nhận. Không nên chỉ kiểm tra lớp cuối cùng.

### Bài tập 4 — Khi nào test bị blocked?

Yêu cầu không nói hai mã khuyến mãi có cộng dồn hay không. Bộ test có các trường hợp:

- Áp dụng một mã hợp lệ.
- Áp dụng một mã hết hạn.
- Áp dụng hai mã hợp lệ.

**Câu hỏi:** Test nào có thể chạy, test nào cần làm rõ?

**Đáp án gợi ý:** Hai test một mã có thể chạy nếu chính sách cho mã hợp lệ và mã hết hạn đã rõ. Test hai mã cần blocked/pending clarification vì expected result chưa có căn cứ. Không nên dừng toàn bộ suite nếu các test độc lập có oracle rõ.

### Bài tập 5 — Phân biệt actual và expected

Trong build hiện tại, khi nhập mã thứ hai, hệ thống tự thay mã thứ nhất. Tester cho rằng phải cộng dồn vì cả hai đều hợp lệ.

**Câu hỏi:** Thông tin nào đang là actual, thông tin nào là kỳ vọng? Cần làm gì trước khi tạo defect?

**Đáp án gợi ý:** Actual là hệ thống thay mã thứ nhất bằng mã thứ hai trong build/môi trường đã thử. Cộng dồn là kỳ vọng cá nhân cho tới khi có yêu cầu hoặc quyết định xác nhận. Cần tìm nguồn chính sách, đặt câu hỏi cho chủ sở hữu, ghi quyết định. Chỉ sau đó mới so sánh actual với expected và tạo defect nếu có sai khác.

### Bài tập 6 — Xử lý hai nguồn mâu thuẫn

Tài liệu yêu cầu ghi “người tạo được hủy lịch trước giờ bắt đầu”. Hướng dẫn vận hành hiện hành ghi “nhân viên hỗ trợ có thể hủy lịch thay người tạo”.

**Câu hỏi:** Có chắc hai nguồn mâu thuẫn không? Cần làm rõ gì?

**Đáp án gợi ý:** Chưa chắc. Hướng dẫn có thể mô tả quyền ủy quyền riêng. Cần xác nhận vai trò hỗ trợ, điều kiện ủy quyền, phạm vi lịch, trạng thái, thời hạn và log/audit. Nếu hai quy tắc áp dụng cùng trường hợp nhưng kết quả trái nhau, chuyển người sở hữu chính sách quyết định và cập nhật nguồn chuẩn.

### Bài tập 7 — Viết lại tiêu chí chấp nhận

Yêu cầu: “Hệ thống gửi thông báo nhanh khi lịch thay đổi.”

**Nhiệm vụ:** Nêu các câu hỏi và một tiêu chí có thể kiểm chứng sau khi đã có quyết định.

**Đáp án gợi ý:** Làm rõ ai nhận, loại thay đổi nào, kênh nào, “nhanh” đo từ sự kiện nào, thời hạn, tỷ lệ thành công, retry và xử lý gửi trùng. Ví dụ minh họa sau khi phê duyệt: “Khi lịch CONFIRMED đổi thời gian, hệ thống tạo một thông báo cho người tham dự đã đăng ký trong vòng 60 giây kể từ khi cập nhật được commit; thông báo có ID sự kiện duy nhất để không gửi trùng khi retry.” Ngưỡng 60 giây và cơ chế chống trùng phải do dự án thống nhất, không tự áp dụng.

## 15. Checklist trước khi kết luận pass/fail

- [ ] Đã xác định đúng **yêu cầu, phiên bản và nguồn chuẩn**?
- [ ] Đã hiểu rõ **tác nhân, quyền, tiền điều kiện, dữ liệu, thời điểm và phạm vi**?
- [ ] Expected result đến từ **yêu cầu/tiêu chí/quyết định được phê duyệt**, không phải sở thích?
- [ ] Đã phân biệt **actual behavior** với **expected result**?
- [ ] Có tình huống cụ thể giúp giải thích phần mơ hồ hoặc thiếu điều kiện?
- [ ] Nếu có nhiều cách hiểu, đã ghi rõ tác động và hỏi người có thẩm quyền?
- [ ] Nếu nguồn mâu thuẫn, đã xác định phạm vi chung và người quyết định?
- [ ] Test oracle có thể kiểm tra cả **đầu ra và hậu điều kiện** cần thiết?
- [ ] Test độc lập có thể tiếp tục đã được tách khỏi test đang blocked?
- [ ] Giả định tạm thời có người duyệt, phạm vi, thời hạn và rủi ro rõ?
- [ ] Quyết định làm rõ đã được cập nhật vào requirement, acceptance criteria và test?
- [ ] Kết quả test gắn với **build, môi trường, dữ liệu và bằng chứng**?

---

## Ghi nhớ

Tester không được biến **kỳ vọng cá nhân** hoặc **hành vi hiện tại** thành quy tắc đúng nếu chưa có căn cứ. Khi yêu cầu chưa đủ rõ, hãy xác định khoảng trống, tạo tình huống phân biệt, tìm nguồn chuẩn, đặt câu hỏi trung lập và ghi quyết định của người có thẩm quyền. Sau đó chuyển câu trả lời thành **yêu cầu và tiêu chí chấp nhận có thể kiểm chứng**, cập nhật oracle và test case. Phần chưa có quyết định phải được thể hiện minh bạch là **blocked/pending clarification** hoặc giả định tạm thời đã được phê duyệt. Cách làm này giúp báo cáo pass/fail đáng tin cậy, giảm lỗi do hiểu sai và bảo vệ chất lượng của sản phẩm bàn giao.
