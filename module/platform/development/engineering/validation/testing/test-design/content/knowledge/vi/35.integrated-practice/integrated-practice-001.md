# Thiết kế bộ test cho biểu mẫu bằng phân lớp và giá trị biên

Thiết kế test cho biểu mẫu thường bắt đầu bằng việc thử vài giá trị hợp lệ và không hợp lệ ở từng ô. Cách làm đó dễ bỏ sót các lớp dữ liệu, điểm biên và tương tác giữa nhiều trường. Một biểu mẫu có thể nhận đúng từng trường riêng lẻ nhưng vẫn xử lý sai khi người dùng gửi nhiều lỗi cùng lúc, nhập khoảng trắng, dùng ký tự Unicode hoặc gửi request bỏ qua kiểm tra ở trình duyệt.

Bài thực hành này đi từ đặc tả biểu mẫu đến bộ test có thể thực thi. Ta sẽ phân rã yêu cầu, xác định lớp tương đương cho từng trường, chọn giá trị biên, thiết kế test mức toàn biểu mẫu, ghi expected result và liên kết test với quy tắc cần bảo vệ.

Trong **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kỳ vọng và khả năng truy vết rõ ràng. Phân lớp tương đương giúp chọn đại diện từ các nhóm đầu vào có hành vi giống nhau; phân tích giá trị biên tập trung vào những điểm mà lỗi thường xuất hiện ở giới hạn cho phép. Khi kết hợp hai kỹ thuật, bộ test có thể bao phủ có ý nghĩa mà không phải thử mọi giá trị có thể nhập.

## 1. Bài toán thực hành: biểu mẫu đăng ký hội thảo

Giả sử sản phẩm có biểu mẫu đăng ký tham dự một hội thảo. Người dùng điền thông tin, chấp nhận điều khoản và gửi biểu mẫu. Hệ thống xác thực dữ liệu ở trình duyệt và máy chủ, sau đó tạo một bản đăng ký.

Đặc tả nghiệp vụ được thống nhất như sau. Đây là quy tắc của bài tập; trong dự án thực tế, tester cần xác nhận từng quy tắc với product owner trước khi tạo test.

| Trường | Quy tắc |
|---|---|
| Họ và tên | Bắt buộc; sau khi trim khoảng trắng đầu/cuối và chuẩn hóa Unicode NFC, độ dài từ 2 đến 80 code point; chỉ gồm chữ cái, dấu kết hợp, dấu cách, dấu gạch nối và dấu nháy đơn |
| Email | Bắt buộc; trim khoảng trắng đầu/cuối; đúng cú pháp email theo quy tắc ứng dụng; tối đa 254 ký tự; email được so sánh không phân biệt hoa thường khi kiểm tra đăng ký trùng |
| Số người tham dự | Bắt buộc; số nguyên từ 1 đến 5; sau trim chỉ chấp nhận chữ số ASCII; không chấp nhận số thập phân, số âm hoặc ký hiệu |
| Ghi chú | Không bắt buộc; tối đa 500 code point sau chuẩn hóa NFC; cho phép chữ, số, dấu câu và xuống dòng |
| Chấp nhận điều khoản | Bắt buộc phải được chọn |
| Trạng thái hội thảo | Chỉ nhận đăng ký khi trạng thái là OPEN |
| Gửi biểu mẫu | Nếu dữ liệu hợp lệ và chưa có đăng ký trùng, tạo đúng một bản ghi và hiển thị xác nhận |

Các quy tắc toàn biểu mẫu:
- Lỗi xác thực phải gắn với đúng trường hoặc đúng cấp biểu mẫu.
- Khi có lỗi, không tạo bản ghi đăng ký.
- Dữ liệu hợp lệ của người dùng được giữ lại khi biểu mẫu hiển thị lỗi.
- Máy chủ phải áp dụng cùng quy tắc quan trọng như trình duyệt; không được tin dữ liệu chỉ vì client đã kiểm tra.
- Một email đã đăng ký cho cùng hội thảo không được tạo bản ghi thứ hai. Việc so sánh email không phân biệt hoa thường và bỏ khoảng trắng đầu/cuối.
- Nếu hội thảo đã CLOSED, request bị từ chối và không tạo bản ghi.

### 1.1. Làm rõ điều gì chưa được đặc tả

Trước khi viết test, cần phát hiện các điểm mơ hồ. Ví dụ:
- “80 ký tự” được đếm theo byte, code point hay ký tự người dùng nhìn thấy?
- Email có được chấp nhận dấu cộng trong local part không?
- Khoảng trắng bên trong tên có được phép lặp nhiều lần không?
- Ghi chú có tính ký tự xuống dòng vào độ dài không?
- Nếu hội thảo chuyển sang CLOSED ngay trong lúc gửi, trạng thái nào là nguồn quyết định?
- Khi nhiều request cùng đăng ký một email đến đồng thời, hệ thống ngăn duplicate ở đâu?

Trong bài tập, độ dài tên và ghi chú được tính bằng Unicode code point sau NFC; độ dài email tính theo ký tự ASCII của chuỗi email đã trim; khoảng trắng liên tiếp bên trong tên được chấp nhận; máy chủ là nơi quyết định cuối cùng về trạng thái hội thảo và tính duy nhất của email. Các giả định này làm cho expected result có thể kiểm tra được.

Nếu sản phẩm chưa đưa ra quyết định cho một điểm, không nên tự biến phỏng đoán thành expected result. Ghi câu hỏi cần làm rõ và đánh dấu test bị blocked cho tới khi có quy tắc.

## 2. Phân rã yêu cầu thành điều kiện kiểm thử

Trước tiên chuyển đặc tả thành các rule có ID ổn định. ID giúp nối requirement, test case, automation và kết quả chạy.

| Rule ID | Điều kiện cần kiểm tra | Expected behavior |
|---|---|---|
| FRM-NAME-01 | Họ tên bắt buộc | Giá trị rỗng sau trim bị từ chối |
| FRM-NAME-02 | Độ dài tên từ 2 đến 80 | 2 và 80 được chấp nhận; ngoài khoảng bị từ chối |
| FRM-NAME-03 | Tập ký tự tên hợp lệ | Chữ, dấu kết hợp, space, hyphen, apostrophe được chấp nhận |
| FRM-EMAIL-01 | Email bắt buộc và đúng cú pháp ứng dụng | Email hợp lệ được chấp nhận; cú pháp sai bị từ chối |
| FRM-EMAIL-02 | Email tối đa 254 ký tự | 254 được chấp nhận; 255 bị từ chối |
| FRM-EMAIL-03 | Email được trim và so sánh không phân biệt hoa thường | Không tạo duplicate do khác hoa thường hoặc khoảng trắng ngoài |
| FRM-COUNT-01 | Số người tham dự là số nguyên từ 1 đến 5 | 1 và 5 được chấp nhận; ngoài khoảng bị từ chối |
| FRM-COUNT-02 | Chỉ chấp nhận chữ số ASCII sau trim | Decimal, dấu âm, chữ và ký hiệu bị từ chối |
| FRM-NOTE-01 | Ghi chú là tùy chọn | Rỗng được chấp nhận |
| FRM-NOTE-02 | Ghi chú tối đa 500 code point | 500 được chấp nhận; 501 bị từ chối |
| FRM-TERMS-01 | Điều khoản phải được chấp nhận | Checkbox false hoặc thiếu bị từ chối |
| FRM-EVENT-01 | Hội thảo phải OPEN | CLOSED không nhận đăng ký |
| FRM-SUBMIT-01 | Chỉ dữ liệu hợp lệ mới tạo đăng ký | Không có record khi validation fail |
| FRM-SUBMIT-02 | Một email chỉ đăng ký một lần cho cùng hội thảo | Duplicate bị từ chối, không tạo record thứ hai |

Từ đây có thể thấy biểu mẫu có hai loại điều kiện:
- **Điều kiện từng trường:** tên, email, số người, ghi chú và checkbox.
- **Điều kiện kết hợp:** trạng thái hội thảo, duplicate email, nhiều lỗi đồng thời và kết quả submit.

Không nên chỉ tạo test cho từng trường rồi coi như toàn bộ biểu mẫu đã được kiểm tra.

## 3. Phân lớp tương đương cho từng trường

Phân lớp tương đương (Equivalence Partitioning, EP) chia miền đầu vào thành các nhóm mà hệ thống được kỳ vọng xử lý theo cùng một cách. Chọn một hoặc vài đại diện từ mỗi lớp thay vì thử tất cả giá trị.

Một lớp cần có:
- Điều kiện xác định lớp.
- Một hoặc nhiều giá trị đại diện.
- Expected result.
- Lý do các giá trị trong lớp có cùng hành vi.
- Rule ID được bảo vệ.

Nếu hai giá trị có expected result khác nhau, chúng không nên nằm chung một lớp tương đương đối với rule đang xét.

### 3.1. Họ và tên

Quy tắc: sau trim và NFC, tên có 2–80 code point và chỉ chứa ký tự được phép.

| Lớp | Dữ liệu đại diện | Hợp lệ? | Expected |
|---|---|---:|---|
| NAME-V1 | Nguyễn An | Có | Chấp nhận |
| NAME-I1 | A | Không | Lỗi độ dài dưới tối thiểu |
| NAME-I2 | Chuỗi 81 code point | Không | Lỗi độ dài vượt tối đa |
| NAME-I3 | Chuỗi rỗng | Không | Lỗi bắt buộc |
| NAME-I4 | Chỉ có khoảng trắng | Không | Sau trim thành rỗng |
| NAME-I5 | Nguyễn An 2 | Không | Có chữ số ngoài tập ký tự |
| NAME-I6 | An + ký tự điều khiển | Không | Ký tự không được phép |
| NAME-V2 | Jean-Luc O'Neil | Có | Hyphen và apostrophe được phép |
| NAME-V3 | Nguyễn  An | Có | Khoảng trắng liên tiếp được chấp nhận theo đặc tả |

Tên có dấu tiếng Việt là trường hợp quan trọng: không nên chỉ thử ASCII rồi kết luận hỗ trợ Unicode đúng. Có thể tạo hai chuỗi nhìn giống nhau nhưng có cách biểu diễn Unicode khác nhau; sau NFC, hệ thống phải chuẩn hóa và tính độ dài nhất quán.

### 3.2. Email

Quy tắc: email bắt buộc, cú pháp đúng theo quy tắc ứng dụng, tối đa 254 ký tự. Hệ thống trim hai đầu và kiểm tra duplicate không phân biệt hoa thường.

| Lớp | Dữ liệu đại diện | Hợp lệ? | Expected |
|---|---|---:|---|
| EMAIL-E1 | linh@example.com | Có | Chấp nhận |
| EMAIL-E2 | LINH@example.com | Có | Chấp nhận cú pháp; normalize để so duplicate |
| EMAIL-E3 | Có khoảng trắng ngoài quanh email hợp lệ | Có | Trim rồi chấp nhận |
| EMAIL-I1 | Rỗng | Không | Lỗi bắt buộc |
| EMAIL-I1A | Chỉ có khoảng trắng | Không | Sau trim thành rỗng |
| EMAIL-I2 | linh.example.com | Không | Thiếu dấu @ |
| EMAIL-I3 | @example.com | Không | Thiếu local part |
| EMAIL-I4 | linh@ | Không | Thiếu domain |
| EMAIL-I5 | linh@@example.com | Không | Có nhiều dấu @ |
| EMAIL-I6 | linh@domain | Không | Domain không có dấu chấm theo rule ứng dụng |
| EMAIL-I7 | linh có khoảng trắng bên trong | Không | Có khoảng trắng bên trong |
| EMAIL-I8 | Chuỗi dài 255 ký tự nhưng có cú pháp đúng | Không | Lỗi vượt giới hạn |
| EMAIL-S1 | Email đã tồn tại với khác biệt hoa thường | Không | Lỗi duplicate |

Cần tách lỗi cú pháp khỏi lỗi duplicate. Email duplicate có cú pháp hợp lệ nhưng không được đăng ký lần nữa trong ngữ cảnh hội thảo đó.

Đối với lớp độ dài tối đa, hãy tạo dữ liệu có cú pháp hợp lệ ở cả 254 và 255 ký tự. Không dùng một chuỗi dài tùy ý chứa ký tự sai cú pháp rồi kết luận đã kiểm tra boundary độ dài; test đó có thể fail vì cú pháp trước khi chạm tới giới hạn.

### 3.3. Số người tham dự

Quy tắc: số nguyên 1–5. Sau trim, chỉ chấp nhận chữ số ASCII.

| Lớp | Dữ liệu đại diện | Hợp lệ? | Expected |
|---|---|---:|---|
| COUNT-E1 | 1 | Có | Chấp nhận |
| COUNT-E2 | 3 | Có | Chấp nhận |
| COUNT-E3 | 5 | Có | Chấp nhận |
| COUNT-I1 | 0 | Không | Dưới mức tối thiểu |
| COUNT-I2 | 6 | Không | Vượt mức tối đa |
| COUNT-I3 | -1 | Không | Dấu âm không hợp lệ |
| COUNT-I4 | 1.5 | Không | Không phải số nguyên |
| COUNT-I5 | abc | Không | Không phải chữ số |
| COUNT-I6 | Rỗng hoặc thiếu | Không | Lỗi bắt buộc |
| COUNT-E4 | Có khoảng trắng ngoài quanh số 2 | Có | Trim rồi chấp nhận |

Vì form gửi dữ liệu qua HTTP thường biểu diễn giá trị trường dưới dạng chuỗi, test cần xác định rõ hành vi parse. Ví dụ, chuỗi "2" là dữ liệu hợp lệ của trường form; chuỗi "2.0" bị từ chối dù có thể chuyển thành số thực có giá trị toán học bằng 2.

### 3.4. Ghi chú

Quy tắc: ghi chú tùy chọn, tối đa 500 code point sau NFC.

| Lớp | Dữ liệu đại diện | Hợp lệ? | Expected |
|---|---|---:|---|
| NOTE-E1 | Rỗng | Có | Chấp nhận |
| NOTE-E2 | Một ký tự | Có | Chấp nhận |
| NOTE-E3 | 500 code point | Có | Chấp nhận |
| NOTE-I1 | 501 code point | Không | Lỗi vượt độ dài |
| NOTE-E4 | Văn bản có dấu tiếng Việt và xuống dòng | Có | Chấp nhận và lưu đúng nội dung |

Nếu đặc tả cho phép mọi ký tự ghi chú, không tự thêm giới hạn như “không cho phép emoji” hoặc “không cho phép xuống dòng”. Nếu sản phẩm cần giới hạn tập ký tự, phải ghi thành rule riêng rồi phân lớp cho rule đó.

### 3.5. Chấp nhận điều khoản

Đây là trường boolean, có hai lớp:
- TERMS-E1: true/đã chọn — hợp lệ.
- TERMS-I1: false/chưa chọn — không hợp lệ.

Cần kiểm tra cả trường hợp checkbox không xuất hiện trong payload. Với HTML form thông thường, checkbox không được chọn có thể không gửi key; backend phải hiểu trạng thái thiếu là false và từ chối.

### 3.6. Trạng thái hội thảo

Trạng thái là dữ liệu miền (domain state), không phải input người dùng được tự do sửa.

- EVENT-E1: OPEN — cho phép đăng ký nếu các trường hợp lệ.
- EVENT-I1: CLOSED — từ chối đăng ký.
- EVENT-I2: trạng thái không xác định hoặc không tồn tại — xử lý an toàn theo contract, không tạo record.

Nếu hệ thống có trạng thái DRAFT, CANCELLED hoặc FULL, cần xác định expected behavior cho từng trạng thái. Không gộp chúng vào CLOSED nếu quy tắc nghiệp vụ khác nhau.

## 4. Phân tích giá trị biên

Phân lớp tương đương cho biết nhóm nào cần đại diện. Phân tích giá trị biên (Boundary Value Analysis, BVA) tập trung vào các giá trị ngay dưới, tại và ngay trên giới hạn. Lỗi thường xuất hiện do dùng sai toán tử, sai đơn vị đếm, ép kiểu hoặc kiểm tra trước/sau chuẩn hóa không nhất quán.

Với miền đóng từ min đến max, bộ cơ bản gồm:
- min - 1.
- min.
- min + 1.
- max - 1.
- max.
- max + 1.

Đối với độ dài, dùng số code point chính xác. Đối với số người, dùng giá trị nguyên lân cận và thêm lớp sai kiểu như decimal.

### 4.1. Boundary cho họ tên

Giới hạn 2–80 code point:

| Test | Độ dài | Giá trị | Expected |
|---|---:|---|---|
| BVA-NAME-01 | 1 | Dưới min | Từ chối |
| BVA-NAME-02 | 2 | Tại min | Chấp nhận |
| BVA-NAME-03 | 3 | Trên min | Chấp nhận |
| BVA-NAME-04 | 79 | Dưới max | Chấp nhận |
| BVA-NAME-05 | 80 | Tại max | Chấp nhận |
| BVA-NAME-06 | 81 | Trên max | Từ chối |

Các chuỗi dùng cho test độ dài cần chứa ký tự hợp lệ. Nếu test 81 ký tự lại có chữ số, kết quả fail không chứng minh được giới hạn độ dài.

### 4.2. Boundary cho email

Giới hạn 254 ký tự:

| Test | Độ dài | Cú pháp | Expected |
|---|---:|---|---|
| BVA-EMAIL-01 | 253 | Hợp lệ | Chấp nhận |
| BVA-EMAIL-02 | 254 | Hợp lệ | Chấp nhận |
| BVA-EMAIL-03 | 255 | Hợp lệ về cú pháp | Từ chối vì độ dài |

Dữ liệu 254/255 ký tự nên được tạo bằng helper chuyên dụng và kiểm tra trước rằng nó thỏa cú pháp. Nếu email 255 ký tự cũng sai cú pháp, test không cô lập được boundary cần kiểm tra.

### 4.3. Boundary cho số người tham dự

Giới hạn 1–5:

| Test | Giá trị | Expected |
|---|---:|---|
| BVA-COUNT-01 | 0 | Từ chối |
| BVA-COUNT-02 | 1 | Chấp nhận |
| BVA-COUNT-03 | 2 | Chấp nhận |
| BVA-COUNT-04 | 4 | Chấp nhận |
| BVA-COUNT-05 | 5 | Chấp nhận |
| BVA-COUNT-06 | 6 | Từ chối |

Các lớp sai kiểu như -1, 1.5, abc và chuỗi rỗng cần test riêng vì chúng kiểm tra parsing/type validation, không chỉ kiểm tra biên số nguyên.

### 4.4. Boundary cho ghi chú

Giới hạn 0–500 code point:

| Test | Độ dài | Expected |
|---|---:|---|
| BVA-NOTE-01 | 0 | Chấp nhận |
| BVA-NOTE-02 | 1 | Chấp nhận |
| BVA-NOTE-03 | 499 | Chấp nhận |
| BVA-NOTE-04 | 500 | Chấp nhận |
| BVA-NOTE-05 | 501 | Từ chối |

Ghi chú rỗng là hợp lệ vì trường tùy chọn. Đừng áp dụng quy tắc bắt buộc giống tên và email cho trường này.

## 5. Kết hợp EP và BVA để tạo test case

EP và BVA bổ sung cho nhau:
- EP giúp chọn đại diện của các lớp hợp lệ và không hợp lệ.
- BVA chọn các điểm sát giới hạn của lớp có miền số hoặc độ dài.
- Test tương tác kiểm tra các rule phụ thuộc lẫn nhau hoặc kết quả toàn biểu mẫu.

Không cần tạo mọi tổ hợp giữa mọi trường. Nếu có 5 trường với nhiều lớp, tích Descartes có thể tạo ra hàng nghìn tổ hợp không đem lại nhiều thông tin. Thay vào đó:
1. Kiểm tra từng lớp và boundary độc lập.
2. Có một trường hợp nominal với tất cả dữ liệu hợp lệ.
3. Tạo test kết hợp cho rule liên trường hoặc trạng thái.
4. Tạo test nhiều lỗi đồng thời để kiểm tra cách form phản hồi.
5. Dùng pairwise hoặc risk-based combination nếu các trường có tương tác phức tạp.

### 5.1. Test case mức trường

| Test ID | Rule | Input / precondition | Expected result |
|---|---|---|---|
| FORM-NAME-01 | FRM-NAME-01 | Tên rỗng | Hiển thị lỗi bắt buộc; không submit |
| FORM-NAME-02 | FRM-NAME-02 | Tên dài 1 code point | Lỗi dưới min |
| FORM-NAME-03 | FRM-NAME-02 | Tên dài 2 code point | Hợp lệ |
| FORM-NAME-04 | FRM-NAME-02 | Tên dài 80 code point | Hợp lệ |
| FORM-NAME-05 | FRM-NAME-02 | Tên dài 81 code point | Lỗi vượt max |
| FORM-NAME-06 | FRM-NAME-03 | Tên chứa chữ số | Lỗi ký tự |
| FORM-NAME-07 | FRM-NAME-03 | Tên có dấu tiếng Việt dạng Unicode hợp lệ | Chấp nhận sau NFC |
| FORM-EMAIL-01 | FRM-EMAIL-01 | Email hợp lệ | Chấp nhận |
| FORM-EMAIL-02 | FRM-EMAIL-01 | Email thiếu @ | Lỗi cú pháp |
| FORM-EMAIL-03 | FRM-EMAIL-02 | Email dài 254 ký tự hợp lệ | Chấp nhận |
| FORM-EMAIL-04 | FRM-EMAIL-02 | Email dài 255 ký tự hợp lệ về cú pháp | Lỗi độ dài |
| FORM-EMAIL-05 | FRM-EMAIL-03 | Email đã đăng ký với khác biệt hoa thường | Lỗi duplicate |
| FORM-COUNT-01 | FRM-COUNT-01 | Số người = 0 | Lỗi dưới min |
| FORM-COUNT-02 | FRM-COUNT-01 | Số người = 1 | Chấp nhận |
| FORM-COUNT-03 | FRM-COUNT-01 | Số người = 5 | Chấp nhận |
| FORM-COUNT-04 | FRM-COUNT-01 | Số người = 6 | Lỗi vượt max |
| FORM-COUNT-05 | FRM-COUNT-02 | Số người = 1.5 | Lỗi kiểu dữ liệu |
| FORM-COUNT-06 | FRM-COUNT-02 | Số người = abc | Lỗi kiểu dữ liệu |
| FORM-NOTE-01 | FRM-NOTE-01 | Ghi chú rỗng | Chấp nhận |
| FORM-NOTE-02 | FRM-NOTE-02 | Ghi chú 500 code point | Chấp nhận |
| FORM-NOTE-03 | FRM-NOTE-02 | Ghi chú 501 code point | Lỗi vượt max |
| FORM-TERMS-01 | FRM-TERMS-01 | Checkbox chưa chọn | Lỗi điều khoản |
| FORM-TERMS-02 | FRM-TERMS-01 | Checkbox đã chọn | Chấp nhận điều kiện trường |

Bảng này là bộ đại diện, không phải giới hạn tối đa. Các giá trị 3, 79, 253, 499 và các lớp cú pháp email khác có thể được thêm vào bộ parameterized test để kiểm tra đầy đủ các điểm biên và lớp đã xác định.

### 5.2. Test case mức toàn biểu mẫu

| Test ID | Precondition và input | Action | Expected result |
|---|---|---|---|
| FORM-ALL-01 | Tất cả trường hợp lệ; event OPEN; email chưa tồn tại | Submit | Tạo đúng 1 record; hiển thị xác nhận |
| FORM-ALL-02 | Tên sai, các trường khác hợp lệ | Submit | Lỗi gắn đúng trường tên; không tạo record |
| FORM-ALL-03 | Email sai cú pháp, số người sai | Submit | Hiển thị cả hai lỗi; không tạo record |
| FORM-ALL-04 | Checkbox thiếu trong payload | Gửi request tới server | Từ chối; không tạo record |
| FORM-ALL-05 | Event CLOSED, mọi trường hợp lệ | Submit | Từ chối theo trạng thái; không tạo record |
| FORM-ALL-06 | Email đã tồn tại với chữ hoa/thường khác nhau | Submit | Duplicate bị từ chối; số record không tăng |
| FORM-ALL-07 | Form có nhiều lỗi và có một số trường hợp hợp lệ | Submit | Hiển thị lỗi; giữ lại dữ liệu hợp lệ theo quy tắc |
| FORM-ALL-08 | Client validation bị bỏ qua, gửi dữ liệu sai trực tiếp tới API | Submit API | Server từ chối; không tạo record |
| FORM-ALL-09 | Double click hoặc gửi lại cùng request sau khi đã thành công | Submit lặp | Không tạo đăng ký trùng theo contract idempotency hoặc uniqueness |
| FORM-ALL-10 | Hai request đồng thời dùng cùng email và event | Submit đồng thời | Chỉ một đăng ký được tạo; request còn lại nhận kết quả duplicate phù hợp |

FORM-ALL-09 chỉ được áp dụng nếu contract sản phẩm yêu cầu xử lý submit lặp an toàn. Nếu hệ thống chưa có cam kết idempotency, cần xác nhận behavior mong đợi và phân biệt với rule unique email. FORM-ALL-10 là test integration/concurrency; không thể thay bằng hai lần submit tuần tự.

## 6. Viết test case đủ rõ để có thể thực thi

Một test case tốt không chỉ ghi “nhập email sai”. Nó cần xác định dữ liệu, trạng thái, hành động và kết quả cụ thể.

Mẫu:

| Trường | Nội dung |
|---|---|
| Test ID | FORM-EMAIL-04 |
| Requirement / Rule | FRM-EMAIL-02 |
| Objective | Từ chối email vượt giới hạn tối đa |
| Preconditions | Hội thảo OPEN; email chưa tồn tại |
| Test data | Email có cú pháp hợp lệ, dài đúng 255 ký tự |
| Steps | Điền các trường hợp lệ; nhập email; submit |
| Expected result | Lỗi EMAIL_TOO_LONG gắn với trường email; không tạo record |
| Test level | API integration hoặc UI validation |
| Priority | High |
| Evidence | Response/error code và truy vấn xác minh không có record mới |

Expected result nên có cả:
- **Kết quả chức năng:** accept/reject, trạng thái hoặc record được tạo.
- **Kết quả validation:** field error code hoặc lỗi form-level.
- **Side effect:** có hoặc không có dữ liệu được lưu.
- **Tính toàn vẹn:** dữ liệu không bị cắt cụt hoặc biến đổi ngoài quy tắc.

Không nên chỉ kiểm tra thông báo chữ trên UI nếu mục tiêu còn bao gồm dữ liệu persistence. Có thể kiểm tra error code ổn định ở API và kiểm tra bản dịch thông báo ở một test UI riêng.

## 7. Tách test validation phía client và phía server

Trình duyệt giúp người dùng sửa dữ liệu sớm, nhưng không phải ranh giới tin cậy. Request có thể được gửi bằng curl, script, mobile app cũ hoặc một client đã bị sửa.

### 7.1. Client-side validation

Kiểm tra:
- Trường bắt buộc được báo trước khi submit.
- Boundary được xử lý đúng trong UI.
- Lỗi gắn đúng input.
- Focus hoặc accessibility behavior phù hợp nếu được yêu cầu.
- Dữ liệu đã nhập không bị xóa khi có lỗi.
- Không tạo request nếu form bị chặn ở client theo thiết kế.

### 7.2. Server-side validation

Kiểm tra:
- Request thiếu field hoặc sai kiểu bị từ chối.
- Boundary được xác minh lại ở server.
- Client gửi giá trị vượt giới hạn không thể vượt qua validation.
- Duplicate email được kiểm tra trong ngữ cảnh hội thảo.
- Event CLOSED không nhận đăng ký.
- Không tạo record khi validation fail.
- Hai request đồng thời không thể cùng vượt qua uniqueness constraint.

Một bộ test chỉ chạy trong trình duyệt không chứng minh server-side validation an toàn. Cần có API/integration test gửi payload trực tiếp.

## 8. Kiểm tra chuẩn hóa dữ liệu trước và sau validation

Trim và Unicode normalization có thể làm thay đổi dữ liệu được dùng để kiểm tra độ dài hoặc duplicate. Thứ tự xử lý phải thống nhất với đặc tả.

Ví dụ:
- Tên có khoảng trắng ở hai đầu: trim rồi tính độ dài.
- Tên Unicode có dạng tổ hợp: chuẩn hóa NFC rồi tính code point.
- Email có khoảng trắng ngoài: trim rồi kiểm tra cú pháp.
- Email khác hoa thường: normalize theo quy tắc duplicate đã công bố.
- Ghi chú có newline: giữ nguyên nội dung hợp lệ và tính newline theo cách đếm đã quy định.

Một test boundary chỉ chính xác khi biết hệ thống đếm trước hay sau normalization. Nếu client và server thực hiện khác thứ tự, cùng một input có thể được client chấp nhận nhưng server từ chối, hoặc ngược lại.

### 8.1. Tránh test dữ liệu Unicode mơ hồ

Với chuỗi Unicode, số byte UTF-8, số code point và số grapheme cluster có thể khác nhau. Nếu yêu cầu nói “ký tự”, product owner cần chọn cách đếm. Trong bài tập này, rule đã chỉ rõ code point sau NFC. Vì vậy, helper tạo dữ liệu phải đếm đúng code point, không dùng độ dài byte.

## 9. Chọn test kết hợp mà không tạo tích tổ hợp quá lớn

Nếu test mọi lớp của mọi trường cùng nhau, số tổ hợp tăng nhanh. Ví dụ, chỉ cần 4 lớp cho mỗi trường trong 5 trường đã có 1.024 tổ hợp. Phần lớn tổ hợp không cung cấp thêm bằng chứng nếu các trường độc lập.

Cách tiếp cận:
1. Bao phủ từng equivalence class và boundary độc lập.
2. Tạo một test nominal với mọi trường hợp hợp lệ.
3. Kiểm tra các rule liên trường như duplicate email và event state.
4. Kiểm tra một số tổ hợp lỗi để xác minh form hiển thị nhiều lỗi.
5. Dùng pairwise cho các trường có tương tác đáng kể nhưng không bắt buộc mọi tổ hợp.
6. Dành test concurrency cho uniqueness hoặc capacity khi có risk race condition.

### 9.1. Khi nào cần pairwise?

Pairwise có ích khi nhiều tham số có thể tương tác, ví dụ:
- Browser và loại input.
- Locale và định dạng số.
- Trạng thái hội thảo và quyền người dùng.
- Client version và API validation behavior.

Pairwise bảo đảm mọi cặp giá trị được xuất hiện trong ít nhất một test theo mô hình đã chọn; nó không bảo đảm phát hiện lỗi chỉ xuất hiện khi ba hoặc nhiều điều kiện cùng xảy ra. Với risk cao, cần thiết kế tổ hợp cụ thể theo business rule.

### 9.2. Không dùng pairwise thay cho boundary

Pairwise là kỹ thuật tổ hợp tham số. Nó không tự động tạo ra giá trị ngay dưới, tại và trên biên. Trước hết phải xác định lớp và boundary; sau đó mới chọn cách kết hợp các trường hợp với nhau.

## 10. Traceability từ rule đến test và evidence

Mỗi test cần liên kết với rule mà nó bảo vệ. Một rule có thể có nhiều test; một test mức biểu mẫu có thể xác minh nhiều rule nếu input và oracle chứng minh được từng rule đó.

Ví dụ mapping:

| Rule ID | Test IDs | Evidence |
|---|---|---|
| FRM-NAME-02 | BVA-NAME-01 đến BVA-NAME-06 | Kết quả validation và error code |
| FRM-EMAIL-02 | BVA-EMAIL-01 đến BVA-EMAIL-03 | Email boundary được accept/reject |
| FRM-COUNT-01 | BVA-COUNT-01 đến BVA-COUNT-06 | Kết quả kiểm tra số nguyên |
| FRM-NOTE-02 | BVA-NOTE-01 đến BVA-NOTE-05 | Độ dài sau NFC |
| FRM-TERMS-01 | FORM-TERMS-01, FORM-TERMS-02 | Checkbox state và response |
| FRM-EVENT-01 | FORM-ALL-05 | Không tạo record khi CLOSED |
| FRM-EMAIL-03 | FORM-ALL-06, FORM-ALL-10 | Duplicate và concurrency evidence |
| FRM-SUBMIT-01 | FORM-ALL-01 đến FORM-ALL-08 | Record count và form response |

Khi test fail, người đọc có thể tìm được rule liên quan. Khi rule thay đổi, nhóm có thể xác định các test cần xem xét lại.

## 11. Ưu tiên test theo rủi ro

Không phải mọi trường đều có hậu quả như nhau. Sai số người tham dự có thể ảnh hưởng capacity; duplicate registration có thể gây sai số lượng chỗ; sai ghi chú có thể chỉ ảnh hưởng nội dung phụ.

Có thể ưu tiên theo:
- Impact nếu dữ liệu sai được chấp nhận.
- Likelihood của lỗi.
- Exposure: tần suất và số người bị ảnh hưởng.
- Khả năng phát hiện trước khi gây hậu quả.
- Chi phí hoặc mức độ khó khôi phục.

Ví dụ:
- **High:** vượt số người cho phép, duplicate email, submit khi event CLOSED, server-side validation bypass.
- **Medium:** tên/email ở biên độ dài, normalization, nhiều lỗi đồng thời.
- **Low:** cách hiển thị một số thông báo phụ nếu không ảnh hưởng khả năng hoàn thành form.

Mức ưu tiên là ví dụ. Nhóm cần điều chỉnh theo sản phẩm, số lượng chỗ, dữ liệu cá nhân và hậu quả vận hành thực tế.

## 12. Bộ test rút gọn được đề xuất

Sau khi phân tích EP và BVA, có thể tổ chức suite thành các nhóm:

| Nhóm | Nội dung | Mục đích |
|---|---|---|
| Field partitions | Đại diện lớp hợp lệ/không hợp lệ của từng trường | Kiểm tra quy tắc validation |
| Boundary suite | min-1, min, min+1, max-1, max, max+1 | Bắt lỗi toán tử và giới hạn |
| Form integration | Tất cả hợp lệ, nhiều lỗi, giữ dữ liệu, không tạo record | Kiểm tra kết quả toàn biểu mẫu |
| State/business rules | Event OPEN/CLOSED, duplicate email | Kiểm tra rule phụ thuộc trạng thái và dữ liệu |
| Security/bypass | Gửi trực tiếp payload sai tới server | Xác minh server không tin client |
| Concurrency | Hai request cùng email cùng lúc | Xác minh uniqueness ở mức lưu trữ |

Đây là cấu trúc theo mục tiêu, không nhất thiết là sáu file hoặc sáu test suite riêng. Framework có thể dùng parameterized test cho các giá trị cùng lớp, miễn là mỗi row có tên và kết quả riêng trong report.

## 13. Các lỗi thiết kế test thường gặp

| Sai lầm | Vì sao không đủ | Cách khắc phục |
|---|---|---|
| Chỉ thử một giá trị hợp lệ và một giá trị sai | Bỏ sót các lớp khác nhau | Liệt kê equivalence classes trước |
| Chỉ thử min và max | Bỏ qua ngay dưới và ngay trên biên | Dùng bộ min-1/min/min+1 và max-1/max/max+1 |
| Dùng dữ liệu sai nhiều quy tắc cùng lúc | Không biết validation nào gây fail | Cô lập từng rule rồi mới thử lỗi kết hợp |
| Email 255 ký tự nhưng cú pháp sai | Test không cô lập boundary độ dài | Tạo email đúng cú pháp ở cả hai phía |
| Tính độ dài Unicode bằng byte | Expected result không khớp rule | Dùng đúng đơn vị đếm đã đặc tả |
| Chỉ kiểm tra client validation | Có thể bị bypass | Gửi payload trực tiếp tới server |
| Chỉ assert thông báo lỗi | Không biết dữ liệu có bị lưu không | Kiểm tra cả response và persistence |
| Không test nhiều lỗi đồng thời | Form có thể chỉ hiện một lỗi hoặc xóa dữ liệu | Kiểm tra field errors và input retention |
| Không test duplicate đồng thời | Race condition có thể tạo hai record | Integration test với request đồng thời |
| Tạo mọi tổ hợp tham số | Suite lớn, nhiều test ít giá trị | Chọn tổ hợp theo tương tác và risk |

## 14. Quy trình thực hành từ đặc tả đến bộ test

1. **Đọc yêu cầu:** xác định từng trường, kiểu dữ liệu, rule và kết quả submit.
2. **Làm rõ mơ hồ:** đơn vị đếm, normalization, cú pháp, trạng thái và duplicate.
3. **Gán Rule ID:** tách yêu cầu thành điều kiện có thể kiểm tra.
4. **Lập equivalence partition:** nhóm hợp lệ, không hợp lệ và trạng thái đặc biệt.
5. **Chọn boundary:** xác định min/max và giá trị sát biên.
6. **Tạo test data:** bảo đảm dữ liệu chỉ vi phạm đúng rule đang kiểm tra.
7. **Viết test case:** có ID, precondition, input, steps, expected result và oracle.
8. **Thêm test mức form:** kiểm tra nhiều lỗi, giữ dữ liệu, submit và side effect.
9. **Kiểm tra server-side:** bypass client, duplicate và concurrency khi cần.
10. **Liên kết traceability:** nối Rule ID với Test ID và evidence.
11. **Ưu tiên theo risk:** chạy sớm các test có impact cao.
12. **Review coverage:** kiểm tra lớp, biên, tổ hợp và gap còn lại.

### 14.1. Checklist trước khi hoàn tất thiết kế

- Mỗi trường có lớp hợp lệ và không hợp lệ rõ ràng chưa?
- Các lớp có expected result khác nhau đã được tách chưa?
- Mỗi giới hạn số hoặc độ dài có test dưới, tại và trên biên chưa?
- Test boundary có dùng dữ liệu hợp lệ ở các thuộc tính khác không?
- Quy tắc trim và Unicode normalization đã rõ chưa?
- Có test trường bắt buộc, tùy chọn và checkbox thiếu payload không?
- Có test nhiều lỗi đồng thời và giữ lại dữ liệu không?
- Có test trạng thái hội thảo và duplicate email không?
- Server có được kiểm tra độc lập với client không?
- Test có xác minh không tạo record khi validation fail không?
- Mỗi test có Rule ID và expected result cụ thể không?
- Các tổ hợp được chọn dựa trên tương tác và risk chưa?
- Những điểm còn mơ hồ đã được ghi thành câu hỏi cần xác nhận chưa?

## 15. Kết luận

Thiết kế test cho biểu mẫu bằng phân lớp tương đương và giá trị biên cần bắt đầu từ đặc tả rõ ràng. Phân lớp tương đương giúp xác định các nhóm đầu vào có cùng expected behavior; giá trị biên chọn các điểm sát giới hạn nơi lỗi thường xảy ra. Sau đó, test mức toàn biểu mẫu kiểm tra tương tác, trạng thái, nhiều lỗi đồng thời và side effect của thao tác submit.

Bộ test có giá trị khi mỗi case có input được kiểm soát, expected result cụ thể, oracle phù hợp và liên kết tới rule cần bảo vệ. Hãy giữ test từng trường đủ rõ để chẩn đoán, bổ sung integration test cho các quy tắc liên trường và server-side, rồi ưu tiên theo risk. Cách làm này tạo ra bộ test có coverage giải thích được và có thể duy trì khi biểu mẫu thay đổi.
