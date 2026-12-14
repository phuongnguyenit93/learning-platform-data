# Phân biệt thực hiện kiểm thử với chỉ chạy chương trình

> **Chạy chương trình** cho biết phần mềm đã làm gì trong một lần thực thi. **Thực hiện kiểm thử** là chủ động tạo điều kiện để quan sát phần mềm, đối chiếu kết quả với một kỳ vọng có cơ sở, rồi đưa ra kết luận có thể kiểm chứng. Hai hoạt động thường diễn ra cùng lúc, nhưng không đồng nghĩa với nhau.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao phần mềm khởi động được, không bị treo hoặc in ra kết quả chưa đủ để khẳng định đã được kiểm thử.
- Nhận diện các thành phần tối thiểu của một hoạt động kiểm thử: mục tiêu, điều kiện, kết quả mong đợi, kết quả thực tế, đối chiếu và bằng chứng.
- Chuyển một thao tác “mở lên rồi thử” thành một phép kiểm tra có kết luận **PASS / FAIL / BLOCKED**.
- Phân biệt kiểm thử thủ công, kiểm thử tự động và kiểm thử khám phá mà không đồng nhất kiểm thử với việc viết test script.
- Diễn đạt chính xác phạm vi của kết luận kiểm thử để tránh hiểu nhầm “chạy được” hoặc “tất cả test đã chạy đều pass” thành “phần mềm không có lỗi”.

## 1. Hai hoạt động có thể trông giống hệt nhau

Hãy hình dung một lập trình viên mở ứng dụng bán hàng, thêm một sản phẩm vào giỏ rồi nhấn **Thanh toán**. Màn hình thanh toán hiện ra và không có thông báo lỗi. Người đó nói: “Tôi đã test, chức năng thanh toán ổn”.

Nhận xét ấy còn thiếu căn cứ. Ta chưa biết người đó định kiểm tra điều gì, kết quả đúng cần là gì, dữ liệu thử là bao nhiêu, đơn hàng đã được lưu hay chưa, tiền đã bị trừ chưa, và có dấu hiệu nào để phát hiện một sai lệch ẩn phía sau màn hình hay không.

Cũng với thao tác **Thanh toán** ấy, một người khác có thể làm kiểm thử thực sự: họ nêu trước rằng “đơn hàng đã thanh toán thành công phải có đúng một giao dịch, tổng tiền bằng giá trị được xác nhận và trạng thái đơn hàng chuyển sang *Đã thanh toán*”. Họ chuẩn bị đơn hàng, thực hiện thao tác, kiểm tra dữ liệu hoặc phản hồi liên quan, so sánh với kỳ vọng và ghi lại kết quả. Các cú nhấp chuột có thể giống nhau; **mục đích, cách quan sát và cơ sở kết luận** mới tạo nên khác biệt.

### Thực thi chương trình là gì?

**Thực thi (execution)** là việc khiến một chương trình hoặc một phần của nó chạy: gọi hàm, khởi động dịch vụ, mở trang, gửi yêu cầu API, chạy một lệnh, chạy một tập lệnh hay tương tác với giao diện. Việc thực thi có thể nhằm học cách phần mềm hoạt động, minh họa tính năng, cài đặt, gỡ lỗi, chạy tác vụ nghiệp vụ, hoặc kiểm thử.

Kết quả của một lần thực thi có thể là giá trị trả về, dòng log, thay đổi trạng thái, bản ghi trong cơ sở dữ liệu, phản hồi mạng hoặc lỗi bị ném ra. Bản thân việc nhìn thấy kết quả **chưa tự động** cho biết kết quả đó đúng hay sai.

### Thực hiện kiểm thử là gì?

**Kiểm thử phần mềm (software testing)** là các hoạt động đánh giá và tìm kiếm thông tin về chất lượng phần mềm theo những mục tiêu xác định. Khi thực hiện **kiểm thử động**, người kiểm thử chạy phần mềm trong các điều kiện đã chọn, quan sát hành vi và đối chiếu với kết quả hoặc thuộc tính mong đợi. Việc kiểm thử còn bao gồm chuẩn bị, thiết kế, ghi nhận và truyền đạt phát hiện; ngoài ra trong phạm vi kiểm thử rộng hơn còn có các hoạt động tĩnh như xem xét tài liệu hoặc mã nguồn mà không chạy chương trình.

Một tình huống thường gặp là **failure (sai hỏng biểu hiện khi chạy)**: phần mềm trả về hành vi khác với điều được yêu cầu. Failure có thể bắt nguồn từ **defect (khiếm khuyết)** trong mã hoặc cấu hình, đôi khi do một **error (sai lầm của con người)** gây ra khi phân tích, thiết kế hay triển khai. Kiểm thử tìm bằng chứng về các sai lệch; còn việc tìm nguyên nhân và sửa mã thường thuộc hoạt động gỡ lỗi (*debugging*).

## 2. Bảng phân biệt: “chạy thử” và “thực hiện kiểm thử”

| Khía cạnh | Chỉ chạy chương trình | Thực hiện kiểm thử |
| --- | --- | --- |
| Câu hỏi chính | “Nó chạy ra sao?” | “Trong điều kiện này, nó có đáp ứng điều mong đợi không?” |
| Mục đích | Xem, trình diễn hoặc sử dụng hành vi | Đánh giá một rủi ro, yêu cầu, giả thuyết hoặc thuộc tính chất lượng |
| Đầu vào và điều kiện | Có thể chọn tùy tiện, không lưu lại | Được chọn có chủ đích; đủ rõ để hiểu và tái hiện |
| Kỳ vọng | Có thể chưa xác định | Có **test oracle**: căn cứ để nhận biết đúng/sai hoặc chấp nhận/không chấp nhận |
| Quan sát | Nhìn thấy output, log hay màn hình | Quan sát những dấu hiệu liên quan trực tiếp đến mục tiêu kiểm thử |
| Đánh giá | “Trông có vẻ ổn”, “không báo lỗi” | So sánh thực tế với kỳ vọng và nêu kết luận có giới hạn rõ ràng |
| Xử lý sai lệch | Có thể bỏ qua hoặc không nhận ra | Ghi lại hiện tượng, điều kiện tái hiện và tác động để xử lý |
| Bằng chứng | Có thể không có | Có thông tin đủ để người khác kiểm tra hoặc tái hiện khi cần |
| Độ tin cậy của kết luận | Khó biết điều gì đã được xác minh | Biết **chính xác điều đã kiểm tra** và điều còn chưa kiểm tra |

**Lưu ý quan trọng:** Không phải cứ dùng `assert` mới là kiểm thử; kiểm thử thủ công có thể dùng mắt, thao tác UI và kiểm tra dữ liệu để đối chiếu. Ngược lại, một script tự động có `assert` nhưng so sánh với kỳ vọng sai cũng không cho kết luận đáng tin. **Chất lượng của kỳ vọng và phép so sánh** quan trọng hơn hình thức công cụ.

Một phép kiểm tra rất nhỏ, chẳng hạn “API `/health` phải phản hồi HTTP 200 trong môi trường kiểm thử”, vẫn là kiểm thử nếu mục tiêu, điều kiện và tiêu chí đã được xác định. Nhưng PASS cho phép kiểm tra đó chỉ chứng minh tín hiệu sức khỏe được hỏi đến, không chứng minh mọi chức năng nghiệp vụ đều hoạt động.

## 3. Các thành phần tạo nên một lần kiểm thử có ý nghĩa

Có thể dùng sáu câu hỏi sau để xem một hoạt động đã đủ cơ sở gọi là **thực hiện kiểm thử** hay chưa.

### 3.1. Đang muốn xác minh điều gì?

Xác định một mục tiêu cụ thể, ví dụ:

- “Đơn hàng **đúng ngưỡng** được miễn phí giao hàng”.
- “Đăng nhập bằng mật khẩu sai **không tạo phiên đăng nhập**”.
- “Khi API nhận mã sản phẩm không tồn tại, nó trả về **404** theo hợp đồng API”.

“Thử xem có lỗi gì không” có thể là điểm khởi đầu của **kiểm thử khám phá**. Nhưng người kiểm thử vẫn cần hình thành câu hỏi, thử nghiệm có mục đích và đánh giá điều quan sát được trong quá trình khám phá.

### 3.2. Đã chọn đầu vào và điều kiện thực hiện chưa?

Một hành vi có thể khác nhau theo dữ liệu, phiên bản, cấu hình, quyền người dùng, thiết bị và trạng thái hệ thống. Vì thế cần xác định điều kiện **đủ để diễn giải kết quả**, chẳng hạn:

| Thành phần | Ví dụ thông tin cần có |
| --- | --- |
| Phiên bản | Bản build hoặc commit được kiểm tra |
| Môi trường | Local, staging, test; cấu hình tính năng liên quan |
| Trạng thái ban đầu | Người dùng chưa đăng nhập; giỏ hàng chưa có mã giảm giá |
| Dữ liệu | Tổng giá trị hàng hóa 500.000 VND; địa chỉ thuộc vùng giao tiêu chuẩn |
| Thao tác | Gửi yêu cầu tính phí hoặc đi đến bước xác nhận đơn hàng |

Không phải ca kiểm thử nào cũng cần ghi mọi chi tiết, nhưng phải có đủ thông tin để người khác hiểu phép kiểm tra. Nếu dữ liệu hoặc môi trường không ổn định, kết quả khó so sánh giữa hai lần chạy.

### 3.3. Biết dựa vào đâu để kết luận đúng hoặc sai chưa?

**Test oracle** là nguồn hoặc nguyên tắc dùng để xác định một hành vi có chấp nhận được hay không. Oracle có thể đến từ yêu cầu nghiệp vụ, quy tắc tính toán, đặc tả API, tiêu chí chấp nhận, tiêu chuẩn đã được thống nhất, hoặc thuộc tính phải luôn đúng (invariant).

Ví dụ, quy định “đơn hàng từ 500.000 VND được miễn phí giao hàng” cho phép đặt kỳ vọng: `shipping_fee(500_000) == 0`. Ta **không** nên dùng giá trị mà bản triển khai đang trả về làm kỳ vọng chỉ vì “hiện tại chương trình chạy như vậy”; nếu bản triển khai sai, phép kiểm tra sẽ vô tình hợp thức hóa lỗi.

Khi chưa có yêu cầu rõ ràng, cần nêu giả định và xác minh với người có thẩm quyền nghiệp vụ. Có những trải nghiệm chỉ đánh giá được một phần bằng chuyên môn, so sánh với sản phẩm tham chiếu hoặc phản hồi người dùng; trong tình huống đó phải ghi rõ mức độ chắc chắn của oracle.

### 3.4. Có thực thi và quan sát đúng điểm cần kiểm tra không?

Thực thi là phần thường nhìn thấy rõ nhất: gọi hàm, gửi request, nhấp nút hoặc chạy bộ test. Tuy nhiên cần thu thập **đúng dấu hiệu** để đánh giá mục tiêu. Nếu mục tiêu là “đơn hàng được ghi chính xác”, chỉ thấy một thông báo thành công có thể chưa đủ: cần kiểm tra trạng thái đơn hàng hoặc phản hồi từ hệ thống có giá trị xác minh.

### 3.5. Có đối chiếu và đưa ra kết luận cụ thể không?

Một ca có thể được ghi nhận theo các trạng thái thường gặp:

| Trạng thái | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **PASS** | Đã thực hiện và bằng chứng phù hợp với tiêu chí đã xác định | Kỳ vọng 0 VND, thực tế 0 VND |
| **FAIL** | Đã thực hiện và quan sát thấy sai lệch so với kỳ vọng | Kỳ vọng 0 VND, thực tế 30.000 VND |
| **BLOCKED** | Chưa đánh giá được vì bị cản trở bởi dữ liệu, môi trường hoặc phụ thuộc | Dịch vụ tính phí không truy cập được trước khi kiểm tra logic |
| **NOT RUN** | Chưa thực hiện | Ca được lên kế hoạch nhưng chưa chạy |

Một tổ chức có thể dùng tên trạng thái khác. Điều cốt lõi là phân biệt **đã kiểm tra và đúng**, **đã kiểm tra và sai**, **chưa thể kiểm tra**, và **chưa kiểm tra**. Không nên đánh dấu PASS chỉ vì script kết thúc mà không có kết luận thực chất; cũng không nên tự động coi mọi sự cố môi trường là lỗi của tính năng đang kiểm tra.

### 3.6. Có thể giải thích hoặc tái hiện phát hiện không?

Khi một kiểm tra thất bại, nên ghi lại dữ liệu, bước thực hiện, kỳ vọng, kết quả thực tế và bằng chứng phù hợp (log, ảnh chụp, request/response, mã lỗi, ID giao dịch thử nghiệm). Một báo cáo tốt cho phép người khác hiểu hiện tượng và điều tra nguyên nhân mà không phải đoán “đã bấm gì”.

Không phải mọi hoạt động kiểm thử khám phá đều có test case viết sẵn. Người kiểm thử có thể vừa hình thành giả thuyết vừa thực hiện, nhưng vẫn cần đối chiếu với một oracle hợp lý và ghi lại phát hiện quan trọng.

## 4. Ví dụ xuyên suốt: chương trình chạy bình thường nhưng sai ở ranh giới

Giả sử cửa hàng có quy tắc phí giao hàng sau, áp dụng cho đơn hàng hợp lệ với giá trị không âm, không có khuyến mãi và thuộc vùng giao tiêu chuẩn:

> Giá trị đơn hàng **từ 500.000 VND trở lên**: phí giao hàng **0 VND**. Giá trị **dưới 500.000 VND**: phí giao hàng **30.000 VND**.

Lập trình viên viết hàm Python:

```python
def shipping_fee(order_total_vnd: int) -> int:
    if order_total_vnd > 500_000:
        return 0
    return 30_000
```

Đoạn mã hợp lệ, có thể chạy và không ném exception với các giá trị đang xét. Tuy nhiên toán tử `>` loại trừ chính giá trị 500.000, trong khi quy tắc nghiệp vụ nói **từ** 500.000 trở lên, tức phải dùng `>=`.

### 4.1. Cách chỉ chạy để quan sát

```python
print(shipping_fee(100_000))   # 30000
print(shipping_fee(500_000))   # 30000
print(shipping_fee(700_000))   # 0
print("Chạy xong")
```

Nếu chỉ thấy cả ba lệnh chạy hết và kết luận “code ổn”, ta đã nhầm **thực thi thành công** với **đáp ứng yêu cầu**. Dòng chữ “Chạy xong” chỉ chứng tỏ lệnh in cuối cùng được thực hiện.

Tuy vậy, nếu người chạy **biết trước** kỳ vọng tại 500.000 phải là 0, chủ động chọn đầu vào 500.000, đọc giá trị 30.000, nhận ra sai lệch và ghi nhận FAIL, thì hành động đó **đã là một kiểm thử thủ công có ý nghĩa**. Sự khác nhau không nằm ở việc dùng `print` hay công cụ test, mà ở **việc chọn điều kiện và đối chiếu với yêu cầu**.

### 4.2. Cách thiết kế phép kiểm tra

Ta chọn ba trường hợp quanh ranh giới. Kết quả mong đợi đến từ **quy tắc nghiệp vụ**, độc lập với đoạn mã:

| Mã ca | Đầu vào (VND) | Căn cứ chọn | Mong đợi (VND) | Thực tế từ mã trên (VND) | Kết luận |
| --- | ---: | --- | ---: | ---: | --- |
| TC-01 | 499.999 | Ngay dưới ngưỡng | 30.000 | 30.000 | PASS |
| TC-02 | 500.000 | Chính ngưỡng, có rủi ro lệch dấu so sánh | 0 | 30.000 | **FAIL** |
| TC-03 | 500.001 | Ngay trên ngưỡng | 0 | 0 | PASS |

Chỉ cần thử 100.000 và 700.000, mọi kết quả đều có vẻ đúng nhưng sai sót ở chính ngưỡng sẽ bị bỏ sót. Đây là lý do thiết kế đầu vào **có chủ đích theo rủi ro** quan trọng hơn việc chạy nhiều lần với những giá trị tùy ý.

### 4.3. Thực hiện kiểm thử bằng mã với kết luận rõ ràng

Có thể dùng một đoạn mã ngắn để tự động so sánh kết quả. Ví dụ dưới đây dùng Python chuẩn, không cần thư viện kiểm thử ngoài:

```python
cases = [
    ("TC-01: ngay dưới ngưỡng", 499_999, 30_000),
    ("TC-02: đúng ngưỡng", 500_000, 0),
    ("TC-03: ngay trên ngưỡng", 500_001, 0),
]

failures = []

for case_name, amount, expected in cases:
    actual = shipping_fee(amount)
    passed = actual == expected
    print(f"{case_name}: {'PASS' if passed else 'FAIL'} "
          f"(expected={expected}, actual={actual})")

    if not passed:
        failures.append((case_name, expected, actual))

# Khi tích hợp vào pipeline, một phép kiểm tra thất bại phải khiến bước test thất bại.
assert not failures, f"Các ca thất bại: {failures}"
```

Với hàm ban đầu, TC-02 có kết quả **FAIL** và `assert` cuối sẽ thất bại, tạo tín hiệu rõ cho người chạy hoặc pipeline. Lệnh `assert` ở đây kiểm tra **kết quả thực tế so với một giá trị kỳ vọng có cơ sở**; nó không tự tạo ra chất lượng kiểm thử nếu giá trị kỳ vọng bị đặt sai.

Sửa đúng nguyên nhân sẽ thay điều kiện thành:

```python
def shipping_fee(order_total_vnd: int) -> int:
    return 0 if order_total_vnd >= 500_000 else 30_000
```

Chạy lại ba ca giúp kiểm tra rằng lỗi tại ranh giới đã được sửa **trong phạm vi các ca đó**. Vẫn chưa thể kết luận hàm xử lý đúng mọi tình huống ngoài giả định ban đầu, chẳng hạn đơn có khuyến mãi, tổng tiền âm, loại tiền tệ khác hoặc nhiều vùng giao hàng. Những trường hợp ấy cần yêu cầu và kiểm thử riêng nếu nằm trong phạm vi sản phẩm.

### 4.4. Vì sao kiểm tra tự động cũng có thể đánh lừa?

Xét phép so sánh sau:

```python
actual = shipping_fee(500_000)
assert actual == actual  # Luôn đúng với giá trị số nguyên này, nhưng vô ích.
```

Đoạn code trên chạy thành công mà **không kiểm tra yêu cầu miễn phí giao hàng**. Tương tự, một bài test chỉ khẳng định “đối tượng được tạo ra” không đủ để chứng minh các quy tắc nghiệp vụ bên trong đối tượng là đúng. Tên hàm `test_*`, dòng chữ `PASS`, số lượng test lớn hoặc một dashboard màu xanh không thay thế được oracle phù hợp.

## 5. Ví dụ kiểm thử thủ công trên giao diện đăng nhập

Không phải chức năng nào cũng có thể hiểu qua một hàm thuần. Giả sử có hai yêu cầu đã được xác nhận:

1. Tài khoản đã đăng ký nhập **mật khẩu sai** phải thấy thông báo “Thông tin đăng nhập không hợp lệ”.
2. Sau lần nhập sai ấy, hệ thống **không được tạo phiên đăng nhập được xác thực** cho tài khoản.

### Chỉ thao tác để xem ứng dụng

Người dùng mở trang đăng nhập, gõ vài ký tự, nhấn **Đăng nhập**, thấy một thông báo và nói “chức năng có phản hồi”. Ta mới biết giao diện đã phản ứng; chưa biết nội dung thông báo có đúng không và tài khoản có được xác thực sai cách ở phía hệ thống hay không.

### Thực hiện một ca kiểm thử thủ công

| Trường thông tin | Nội dung minh họa |
| --- | --- |
| Mã / mục tiêu | LOGIN-NEG-01 — từ chối mật khẩu không hợp lệ |
| Điều kiện ban đầu | Có tài khoản thử nghiệm đang hoạt động; phiên đăng nhập đã được xóa; môi trường test ổn định |
| Dữ liệu | Tên đăng nhập hợp lệ và mật khẩu sai có chủ đích; không dùng mật khẩu thật trong báo cáo |
| Thao tác | Mở trang đăng nhập, nhập dữ liệu, nhấn **Đăng nhập** |
| Kỳ vọng 1 | Hiển thị thông báo đúng theo yêu cầu |
| Kỳ vọng 2 | Không có phiên xác thực hợp lệ; chức năng yêu cầu đăng nhập vẫn từ chối truy cập |
| Quan sát | Ghi thông báo thực tế và trạng thái truy cập bằng phương thức được phép trong môi trường test |
| Kết luận | PASS chỉ khi cả hai kỳ vọng đều được đáp ứng; ngược lại ghi rõ sai lệch |

Chỉ nhìn thông báo trên màn hình sẽ không xác minh đầy đủ mục tiêu thứ hai. Có thể kiểm tra bằng cách thử truy cập một chức năng yêu cầu đăng nhập hoặc dùng công cụ kiểm tra phiên phù hợp với môi trường. Không cần người kiểm thử nhìn trực tiếp vào cơ sở dữ liệu nếu đã có tín hiệu đáng tin cậy khác.

### Kiểm thử khám phá có phải kiểm thử không?

**Có**, nếu người thực hiện chủ động học về phần mềm, hình thành câu hỏi/giả thuyết, chọn thao tác để điều tra và đánh giá dấu hiệu quan sát. Ví dụ: “Điều gì xảy ra nếu bấm Đăng nhập liên tục khi kết nối chập chờn?” Người kiểm thử thử trên môi trường phù hợp, quan sát việc tạo phiên và yêu cầu đăng nhập, ghi lại điều kiện dẫn đến hiện tượng khác thường. Họ có thể không có từng bước viết sẵn trước khi bắt đầu nhưng vẫn đang kiểm thử.

Ngược lại, bấm ngẫu nhiên rồi báo “không thấy lỗi” thiếu mục tiêu và thông tin để đánh giá. **Không có test case viết sẵn** không đồng nghĩa **không kiểm thử**; **không có cách đánh giá hành vi** mới là vấn đề.

## 6. Điều gì cần quan sát ngoài việc “không crash”?

Ứng dụng có thể không bị treo nhưng vẫn sai về dữ liệu, quy tắc, quyền truy cập hoặc khả năng đáp ứng. Tùy mục tiêu, kiểm thử cần quan sát thêm những thuộc tính phù hợp:

| Phạm vi | Chỉ chạy có thể quan sát | Muốn kiểm thử cần thêm gì? |
| --- | --- | --- |
| Hàm tính toán | Hàm trả về một số | So sánh với công thức/quy tắc, chọn trường hợp biên |
| API | Có HTTP response | Đối chiếu status, schema, dữ liệu, tác động phụ với hợp đồng API |
| Giao diện | Bấm nút thì chuyển trang | Đối chiếu thông báo, dữ liệu được lưu, quyền truy cập và trạng thái thực tế |
| Luồng tích hợp | Hai dịch vụ đều khởi động | Kiểm tra dữ liệu đi qua hệ thống có đúng và nhất quán không |
| Hiệu năng | Trang “có vẻ mở được” | Có tải đo được, điều kiện đo rõ và ngưỡng chấp nhận đã thống nhất |
| Bảo mật | Đường dẫn trả được trang | Kiểm tra có từ chối truy cập trái quyền trong điều kiện được phép hay không |

Ví dụ, phát biểu “API nhanh” thiếu nghĩa kiểm thử nếu không xác định phép đo, mức tải, môi trường và tiêu chí chấp nhận. Một phép đo 1,3 giây chỉ là **quan sát**; để kết luận PASS hay FAIL cần biết tiêu chí tương ứng. Không nên tự chọn ngưỡng rồi coi đó là yêu cầu của sản phẩm.

Tương tự, lệnh khởi động dịch vụ không báo lỗi cho thấy **dịch vụ khởi động được trong điều kiện ấy**. Nó không xác minh luồng tạo đơn hàng, phân quyền, khôi phục giao dịch hay các yêu cầu còn lại. Đây có thể là một tín hiệu hữu ích trong kiểm tra nhanh (*smoke check*), nhưng phạm vi kết luận phải tương ứng với điều thực sự được đối chiếu.

## 7. Mối quan hệ giữa kiểm thử, thực thi, gỡ lỗi và quan sát vận hành

Các hoạt động dưới đây hỗ trợ nhau nhưng có mục đích khác nhau:

| Hoạt động | Câu hỏi tiêu biểu | Sản phẩm thông tin |
| --- | --- | --- |
| **Thực thi chương trình** | “Chương trình làm gì khi nhận đầu vào này?” | Output, trạng thái, log, hiện tượng khi chạy |
| **Thực hiện kiểm thử** | “Hành vi đó có đáp ứng yêu cầu hoặc thuộc tính cần đánh giá không?” | Kết quả đối chiếu, phát hiện, bằng chứng và phạm vi kết luận |
| **Gỡ lỗi (debugging)** | “Nguyên nhân nào khiến hành vi sai xảy ra, sửa ở đâu?” | Nguyên nhân gốc, thay đổi mã/cấu hình, phép xác minh sau sửa |
| **Quan sát vận hành (monitoring/observability)** | “Hệ thống đang hoạt động như thế nào theo thời gian?” | Metric, log, trace, cảnh báo; có thể cung cấp dữ liệu cho kiểm thử |

Một vòng làm việc điển hình có thể là:

```text
Yêu cầu / rủi ro cần xác minh
             ↓
Thiết kế điều kiện và kết quả mong đợi
             ↓
Thực thi phần mềm và thu thập quan sát
             ↓
Đối chiếu với oracle → PASS / FAIL / BLOCKED
                              │
                        Nếu FAIL
                              ↓
                      Ghi nhận sai lệch
                              ↓
                    Điều tra và sửa lỗi
                              ↓
                      Chạy kiểm tra lại
```

**Gỡ lỗi không thay thế kiểm thử.** Debugger giúp xem biến và luồng điều khiển để tìm nguyên nhân, nhưng muốn xác minh bản sửa vẫn cần đặt kỳ vọng và kiểm tra kết quả. Ngược lại, phát hiện một failure không đòi hỏi người kiểm thử phải biết chính xác dòng mã gây lỗi mới được báo cáo.

**Kiểm thử cũng không nhất thiết chỉ có thực thi:** xem xét yêu cầu hoặc mã nguồn có thể phát hiện khiếm khuyết trước khi chạy chương trình. Bài này tập trung vào tình huống dễ nhầm nhất là **kiểm thử động có bước thực thi**, nơi sự khác nhau nằm ở việc có đánh giá hành vi có mục đích hay không.

## 8. Viết kết quả sao cho người khác hiểu được điều đã kiểm tra

Một ghi nhận hữu ích cần chỉ ra **đối tượng, hoàn cảnh, kỳ vọng, thực tế và kết luận**. Ví dụ sau dành cho lỗi ở ngưỡng phí giao hàng:

```text
Test ID: TC-02
Tiêu đề: Đơn hàng đúng 500.000 VND phải được miễn phí giao hàng
Phiên bản: <mã bản build/commit thực tế>
Môi trường: <môi trường đã chạy>
Điều kiện: Đơn hợp lệ, không giảm giá, khu vực giao tiêu chuẩn
Đầu vào: order_total_vnd = 500000
Bước thực hiện: Gọi shipping_fee(500000)
Kỳ vọng: 0 VND (quy tắc: từ 500.000 VND được miễn phí)
Thực tế: 30000 VND
Kết luận: FAIL
Bằng chứng: <log/output hoặc kết quả chạy có thể đối chiếu>
```

Các trường trong dấu `<...>` là chỗ cần điền dữ liệu **thật** sau khi chạy; không được đoán mã build hoặc khai rằng đã có ảnh chụp khi chưa thu thập. Với một phép thử đơn giản, hồ sơ có thể ngắn hơn, miễn người đọc hiểu được điều đã được đối chiếu.

Hãy so sánh ba cách báo cáo:

| Cách ghi nhận | Vấn đề / giá trị |
| --- | --- |
| “Đã chạy, không lỗi” | Không rõ đã chạy gì, tiêu chí nào và có kiểm tra kết quả không |
| “Test thanh toán PASS” | Có kết luận nhưng phạm vi vẫn quá mơ hồ |
| “Với giỏ 500.000 VND không giảm giá, phí giao hàng mong đợi 0 VND; bản build X trả 30.000 VND ⇒ FAIL” | Có điều kiện, oracle và sai lệch cụ thể; đủ làm cơ sở điều tra |

Kết luận PASS chỉ có ý nghĩa đối với **những điều kiện và thuộc tính đã kiểm tra**. Nếu ba ca phí giao hàng đều PASS, ta có bằng chứng cho ba ca đó; không suy ra hệ thống đúng cho mọi giá trị số, cấu hình và đường đi khác. Kiểm thử làm giảm sự không chắc chắn và giúp tìm vấn đề, chứ không chứng minh tuyệt đối rằng sản phẩm không còn khiếm khuyết.

### Một số ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| “Chạy chương trình thành công tức là test pass” | Chỉ pass nếu có tiêu chí cần đánh giá và bằng chứng phù hợp với tiêu chí đó |
| “Không có exception nghĩa là không có defect” | Lỗi logic có thể trả kết quả sai nhưng hoàn toàn không ném exception |
| “Có nhiều lệnh `assert` tức là kiểm thử tốt” | Assertions cần kiểm tra đúng yêu cầu, trên dữ liệu và điều kiện có khả năng bộc lộ lỗi |
| “Chỉ automation mới là kiểm thử thật” | Kiểm thử thủ công và khám phá cũng hợp lệ khi có mục tiêu, oracle và đánh giá |
| “Mọi FAIL đều là bug trong tính năng” | Cần kiểm tra điều kiện test, dữ liệu, oracle và hạ tầng; đôi khi ca bị BLOCKED hoặc bản thân test có sai sót |
| “Toàn bộ test xanh nghĩa là chất lượng được bảo đảm” | Tập test có giới hạn; kết luận phụ thuộc phạm vi, độ tin cậy và các rủi ro còn lại |

## 9. Checklist chuyển “chạy thử” thành “kiểm thử”

Trước khi nói “đã kiểm thử”, hãy tự trả lời:

1. **Mục tiêu:** Mình đang kiểm tra yêu cầu, rủi ro hay giả thuyết cụ thể nào?
2. **Điều kiện:** Đầu vào, trạng thái ban đầu, phiên bản và môi trường có đủ rõ không?
3. **Oracle:** Mình biết kết quả đúng/sai dựa trên tài liệu hoặc quy tắc đáng tin nào?
4. **Quan sát:** Mình có nhìn vào đúng đầu ra, trạng thái hoặc tác động cần kiểm tra không?
5. **Đối chiếu:** Thực tế có phù hợp với mong đợi không? Nếu chưa đánh giá được, đã phân biệt BLOCKED với PASS/FAIL chưa?
6. **Bằng chứng:** Khi cần, người khác có thể hiểu hoặc tái hiện kết quả không?
7. **Giới hạn:** Mình có diễn đạt rõ phạm vi đã kiểm tra và không suy diễn quá mức không?

Không phải lúc nào cũng cần một test case dài hoặc bộ công cụ chuyên nghiệp. Một phép kiểm tra thủ công trong vài phút vẫn có giá trị nếu trả lời được các câu hỏi cốt lõi. Ngược lại, một vòng chạy tự động kéo dài hàng giờ có thể tạo sự tự tin sai nếu không biết đang đánh giá thuộc tính nào.

## 10. Tự kiểm tra khả năng phân biệt

Đọc các tình huống sau và quyết định: **chỉ thực thi**, **đã thực hiện kiểm thử**, hay **cần thêm thông tin**.

**Tình huống A.** Lập trình viên gọi `shipping_fee(500_000)`, thấy in ra `30000` rồi đóng terminal, không nêu kỳ vọng hoặc đánh giá gì.

**Tình huống B.** Người kiểm thử đọc quy tắc miễn phí từ 500.000 VND, gọi hàm với 500.000 VND, đối chiếu với kỳ vọng 0, ghi nhận thực tế 30.000 VND và tạo báo cáo FAIL.

**Tình huống C.** Một script gọi `/health`, kiểm tra response status bằng `assert status_code == 200`, đánh dấu PASS khi thành công. Nhóm nói “toàn bộ luồng đặt hàng đã được xác minh”.

**Tình huống D.** Người kiểm thử không soạn test case trước. Khi khám phá màn hình đăng nhập, họ đặt giả thuyết nhấn gửi hai lần có thể tạo hai phiên, thử trong môi trường test, đối chiếu với nguyên tắc quản lý phiên đã thống nhất và lưu phát hiện.

**Tình huống E.** API không truy cập được vì môi trường test chưa khởi động; người thực hiện không thể gửi yêu cầu nghiệp vụ và đánh dấu PASS vì “không thấy tính năng báo lỗi”.

<details>
<summary>Gợi ý đáp án và lý do</summary>

- **A — Chỉ thực thi / chưa đủ chứng cứ của kiểm thử.** Có một quan sát nhưng chưa có mục tiêu, oracle hay kết luận. Nếu người thực hiện đã chủ động đối chiếu với quy tắc và nhận ra sai lệch thì đánh giá sẽ khác.
- **B — Đã thực hiện kiểm thử.** Có đầu vào chọn đúng ranh giới, kỳ vọng độc lập, kết quả thực tế và kết luận FAIL.
- **C — Có một phép kiểm thử hẹp, nhưng kết luận quá phạm vi.** Assert kiểm tra tín hiệu `/health`; nó không chứng minh luồng đặt hàng đúng.
- **D — Đã thực hiện kiểm thử khám phá.** Không có test case soạn sẵn vẫn có giả thuyết, điều kiện, đối chiếu và bằng chứng.
- **E — BLOCKED, không phải PASS.** Chưa thực hiện được phép đánh giá tính năng; phải khắc phục hoặc ghi nhận cản trở rồi thử lại.

</details>

## Ghi nhớ

Điểm mấu chốt là **kiểm thử cần một phép đánh giá có căn cứ**. Có thể chạy chương trình mà không kiểm thử; cũng có thể kiểm thử thủ công ngay trong lúc chạy chương trình. Để một kết luận đáng tin, hãy nêu rõ **kiểm tra điều gì, trong điều kiện nào, mong đợi gì, quan sát thấy gì, và kết luận áp dụng tới đâu**. Khi làm được điều đó, việc thực thi mới trở thành bằng chứng hữu ích cho quyết định về chất lượng phần mềm.
