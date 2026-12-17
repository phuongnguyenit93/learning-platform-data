# Chuyển yêu cầu có mã truy vết thành hồ sơ mời đề xuất RFP

Một hồ sơ mời đề xuất (Request for Proposal, RFP) tốt không chỉ hỏi nhà cung cấp “có chức năng này không?”. Nó yêu cầu họ trả lời cùng một vấn đề, trên cùng dữ liệu và bằng bằng chứng có thể kiểm tra. Nhờ đó, bên mua phân biệt được tính năng đã có, việc cần triển khai thêm và lời hứa chưa được chứng minh.

Trong phân tích nghiệp vụ (BUSINESS_ANALYSIS), BA chuyển nhu cầu, quy tắc nghiệp vụ và tiêu chí nghiệm thu thành các yêu cầu có mã truy vết. Ở bước lựa chọn nhà cung cấp, các mã đó phải đi tiếp vào câu hỏi RFP, kịch bản demo, kết quả đánh giá và nghĩa vụ bàn giao. Mục tiêu không phải viết một tài liệu thật dài, mà là giữ nguyên ý nghĩa của yêu cầu khi nó đi từ người dùng đến giải pháp được chào.

## 1. Kết quả cần tạo ra

Sau bài này, người học có thể:

- Chuyển một yêu cầu nghiệp vụ thành câu hỏi RFP đủ rõ để các bên trả lời nhất quán.
- Liên kết mã yêu cầu với dữ liệu thử, kết quả mong đợi và bằng chứng phải cung cấp.
- Tách cách đáp ứng của giải pháp khỏi mức độ đã được chứng minh.
- Quy định cách làm rõ, kiểm tra lại và chuyển yêu cầu vào nghiệm thu.
- Soạn một phần RFP cho tình huống CRM hai chi nhánh mà không biến lời cam kết thành bằng chứng đạt.

**Chuỗi truy vết cần duy trì:**

```text
Nhu cầu nghiệp vụ
  → mã yêu cầu
  → câu hỏi RFP
  → câu trả lời và phụ thuộc của nhà cung cấp
  → kịch bản demo
  → bằng chứng và kết luận đánh giá
  → điều khoản/phụ lục nghiệm thu nếu được lựa chọn
```

Nếu một mắt xích chỉ ghi “đáp ứng theo tài liệu đính kèm” mà không chỉ ra tài liệu nào, phiên bản nào và mục nào, chuỗi này chưa đủ để kiểm chứng.

## 2. RFP nằm ở đâu trong bộ hồ sơ mua sắm?

Ba loại tài liệu có mục đích khác nhau:

| Tài liệu | Câu hỏi chính | Đầu ra cần nhận |
|---|---|---|
| RFI, khảo sát thông tin | Nhà cung cấp có năng lực gì và phụ thuộc vào đâu? | Khả năng sản phẩm, giới hạn, điều kiện triển khai, câu hỏi còn mở |
| RFP, mời đề xuất | Giải pháp nào đáp ứng từng yêu cầu và chứng minh bằng cách nào? | Cách đáp ứng theo mã, phương án triển khai, bằng chứng, khoảng trống và rủi ro |
| RFQ, yêu cầu báo giá | Cùng một phạm vi sẽ tốn những khoản nào? | Chi phí có thể so sánh, giả định, khoản loại trừ và điều kiện báo giá |

RFI giúp phát hiện câu hỏi cần làm rõ, nhưng câu trả lời RFI không tự động chứng minh yêu cầu RFP. RFQ cũng không thay thế RFP: giá thấp không làm một yêu cầu bắt buộc trở thành đạt.

Trong tình huống giả lập của bài, BA chuẩn bị yêu cầu và bằng chứng; bộ phận mua hàng quản lý chào giá và hợp đồng; hội đồng chốt lựa chọn. BA không tự đổi điều kiện bắt buộc, thương lượng nghĩa vụ hợp đồng hay quyết định nhà cung cấp chỉ vì đã tổng hợp bảng trả lời.

## 3. Tình huống CRM dùng xuyên suốt

Đây là đợt mua CRM riêng của một doanh nghiệp tư nhân, có ba nhà cung cấp A, B, C. Không dùng hồ sơ, phương án hay chi phí của bài Fit-Gap để thay cho dữ liệu đợt mua này.

### 3.1. Phạm vi và dữ liệu chung

Doanh nghiệp có hai chi nhánh Bắc và Nam, 100 người dùng, 50.000 hồ sơ. Bộ dữ liệu nhỏ dưới đây dùng để kiểm tra hành vi nghiệp vụ; nó không thay thế phép thử quy mô 50.000 hồ sơ.

| Hồ sơ | Chi nhánh | Mã thành viên | Số tương tác | Chi tiết cần chú ý |
|---|---|---|---:|---|
| B01 | Bắc | TV20 | 3 | Có cùng số liên hệ với N02 |
| B03 | Bắc | TV20 | 4 | Được đề xuất gộp với B01 |
| N02 | Nam | TV21 | 2 | Không được gộp nhầm với B01 chỉ vì dùng chung liên hệ |

Ban đầu có ba hồ sơ, tổng cộng chín tương tác. Quản lý vùng được xem cả hai chi nhánh.

### 3.2. Ba kịch bản bắt buộc

| Mã | Kịch bản chung cho cả ba bên | Kết quả phải chứng minh |
|---|---|---|
| M1 | Nhân viên Bắc tìm kiếm và xuất hồ sơ; quản lý vùng lặp lại trước khi gộp | Nhân viên Bắc chỉ xem và xuất hai hồ sơ Bắc; quản lý vùng xem và xuất đủ ba hồ sơ |
| M2 | Đề xuất gộp B01 với B03; thử tự duyệt; thử gộp nhầm N02 | Người khác có thẩm quyền duyệt việc gộp đúng; còn hai khách, đủ chín tương tác; có nhật ký cả lần từ chối |
| M3 | Xuất dữ liệu khi kết thúc hợp đồng rồi nhập vào môi trường kiểm tra | Có đủ khóa cũ, tương tác, lịch sử gộp và phê duyệt để kiểm tra sau nhập |

Cả M1–M3 đều là điều kiện bắt buộc. Nhà cung cấp chỉ được vào nhóm xếp hạng khi chứng minh đạt cả ba. RFP phải nêu điều này trước khi nhận đề xuất, không đợi thấy giá rồi mới quyết định yêu cầu nào quan trọng.

## 4. Chuẩn hóa yêu cầu trước khi đưa vào RFP

### 4.1. Một câu yêu cầu phải kiểm tra được

Câu “CRM phải quản lý khách hàng tốt, bảo mật và dễ gộp” chưa đủ để mời đề xuất. Nó không nói ai được thao tác, dữ liệu nào được tác động hay thế nào là đạt.

Có thể chuyển thành một yêu cầu cụ thể:

> M2-R02: Khi người đã đề nghị gộp B01 với B03 thực hiện duyệt chính đề nghị đó, hệ thống phải từ chối, không thay đổi dữ liệu khách hàng và ghi lại người thực hiện, đối tượng, hành động, kết quả từ chối.

Đây là mã chi tiết thuộc kịch bản M2. Trong RFP vẫn giữ mã M2 để nhà cung cấp trả lời đúng mã chung; mã con giúp kiểm soát từng tiêu chí, không thay thế hoặc đổi tên kịch bản gốc.

Một yêu cầu gửi đi nên có tối thiểu:

| Thành phần | Vai trò |
|---|---|
| Mã và phiên bản | Nhận diện ổn định, biết đang trả lời bản nào |
| Nội dung yêu cầu | Một hành vi hoặc kết quả rõ ràng |
| Cơ sở nghiệp vụ | Vì sao yêu cầu tồn tại, rủi ro nếu không đáp ứng |
| Phạm vi và dữ liệu | Vai trò, dữ liệu đầu vào, trạng thái trước khi chạy |
| Tiêu chí đạt | Kết quả quan sát hoặc đối chiếu được |
| Mức bắt buộc | Điều kiện qua vòng hay tiêu chí chấm điểm |
| Cách chứng minh | Chạy trực tiếp, tệp xuất, nhật ký, nhập thử hoặc tài liệu liên quan |
| Người xác nhận | Vai trò có trách nhiệm kết luận nghiệp vụ |

Không thêm ngưỡng thời gian, dung lượng hay chứng nhận chưa được bên mua xác nhận rồi trình bày chúng như yêu cầu đã chốt. Ví dụ, bài cho biết có 50.000 hồ sơ nhưng không cho một ngưỡng tìm kiếm tính bằng giây. BA phải đánh dấu câu hỏi về hiệu năng để làm rõ, không tự đặt một ngưỡng trong phần bắt buộc.

### 4.2. Tách yêu cầu khỏi phương án triển khai

Yêu cầu là “người đề nghị không tự duyệt”. Phương án có thể là cấu hình luồng phê duyệt hoặc chức năng đã có sẵn. RFP nên yêu cầu nhà cung cấp giải thích phương án và phụ thuộc, thay vì mặc định mọi bên phải xây đúng một cấu trúc màn hình.

Tuy vậy, không vì trung lập về giải pháp mà làm mờ kết quả. Dù dùng cơ chế nào, kết quả từ chối tự duyệt và dấu vết kiểm tra vẫn phải được chứng minh.

## 5. Lập ma trận yêu cầu – câu hỏi – bằng chứng

Dưới đây là phần lõi có thể đưa vào phụ lục RFP của tình huống.

| Mã chung / mã chi tiết | Nội dung yêu cầu | Câu hỏi trong RFP | Bằng chứng bắt buộc |
|---|---|---|---|
| M1 / M1-R01 | Nhân viên Bắc không được tiếp cận hồ sơ Nam qua tìm kiếm và xuất dữ liệu | Hãy chạy tìm kiếm và xuất trước gộp bằng tài khoản nhân viên Bắc. Quyền được áp dụng ở những bước nào? | Kết quả tìm kiếm và tệp xuất có B01, B03; không có N02; ghi nhận tài khoản và quyền đã dùng |
| M1 / M1-R02 | Quản lý vùng được truy cập cả hai chi nhánh | Lặp lại cùng thao tác và dữ liệu bằng tài khoản quản lý vùng | Kết quả tìm kiếm và tệp xuất đủ B01, B03, N02 |
| M2 / M2-R01 | Gộp đúng B01 và B03 mà không mất tương tác | Trình diễn đề nghị gộp, phê duyệt bởi người khác có thẩm quyền và kết quả sau gộp | Còn hai khách trong toàn bộ bộ thử; khách sau gộp có bảy tương tác, N02 giữ hai tương tác; tổng vẫn là chín |
| M2 / M2-R02 | Không cho người đề nghị tự duyệt | Thử dùng chính người đề nghị để duyệt. Điều gì bị chặn và được ghi lại? | Thao tác bị từ chối, dữ liệu không đổi; nhật ký nhận diện người, đối tượng và kết quả |
| M2 / M2-R03 | Không gộp nhầm N02 do dùng chung số liên hệ | Chạy trường hợp đề nghị gộp sai có N02; giải thích điều kiện nhận diện và kiểm soát gộp | N02 không bị nhập vào khách TV20; có dấu vết từ chối trường hợp sai |
| M3 / M3-R01 | Rời hệ thống vẫn kiểm chứng được dữ liệu | Xuất dữ liệu sau ca gộp hợp lệ và nhập vào môi trường kiểm tra; chỉ rõ định dạng, ánh xạ và công cụ cần dùng | Tệp xuất, mô tả cấu trúc, khóa cũ/ánh xạ, tương tác, lịch sử gộp và phê duyệt; biên bản đối chiếu sau nhập |

Một dòng “có tính năng phân quyền” không thay cho M1-R01 và M1-R02. Tương tự, hình ảnh hai khách sau gộp không chứng minh đã bảo toàn chín tương tác hay đã chặn tự duyệt.

**Lưu ý về thứ tự chạy:** M1 dùng dữ liệu trước gộp. Các nhánh thử bị từ chối của M2 nên khôi phục cùng bộ dữ liệu đầu vào trước mỗi ca; sau đó mới chạy nhánh gộp hợp lệ cho M3. Nếu nhà cung cấp dùng thứ tự khác, họ phải ghi rõ trạng thái dữ liệu của từng ca. Không so sánh kết quả trên những trạng thái đầu vào khác nhau mà không giải thích.

## 6. Thiết kế biểu mẫu trả lời RFP

### 6.1. Bốn loại cách đáp ứng

RFP yêu cầu phân loại từng mã, không chỉ đánh dấu một ô “Có”.

| Phân loại | Ý nghĩa dùng trong hồ sơ | Nội dung phải khai báo |
|---|---|---|
| Sẵn có | Đã có trong phiên bản và gói sản phẩm đề xuất | Phiên bản, gói bản quyền, điều kiện bật và bằng chứng |
| Cấu hình | Đáp ứng bằng cấu hình được sản phẩm hỗ trợ, không viết mã riêng | Hạng mục cấu hình, người thực hiện, thời gian và giới hạn |
| Tùy chỉnh | Cần phát triển hoặc sửa đổi riêng để đáp ứng | Phạm vi phát triển, lịch bàn giao, chi phí, kiểm thử, trách nhiệm nâng cấp |
| Chưa đáp ứng | Chưa có giải pháp đáp ứng trong phạm vi đề xuất | Khoảng trống, tác động và đề xuất xử lý nếu có |

“Sẽ có trong lộ trình” không được ghi là sẵn có. Nếu việc tùy chỉnh chưa hoàn tất để chứng minh ở vòng đánh giá hiện tại, cần ghi riêng trạng thái chưa chứng minh, dù cách dự kiến đáp ứng là tùy chỉnh.

### 6.2. Cách đáp ứng khác với trạng thái bằng chứng

Hai cột trả lời hai câu hỏi riêng:

- **Cách đáp ứng:** Sản phẩm giải quyết yêu cầu bằng cách nào?
- **Trạng thái bằng chứng:** Bên mua đã kiểm tra được điều gì?

Một bên có thể khai “sẵn có” nhưng chỉ trình bày slide. Khi đó, cách đáp ứng là lời khai của nhà cung cấp; kết luận đánh giá vẫn là chưa chứng minh. Ngược lại, một giải pháp cấu hình có thể được chứng minh đầy đủ ngay trong demo nếu chạy đúng phiên bản, đúng quyền và đúng dữ liệu.

### 6.3. Mẫu bảng yêu cầu gửi kèm RFP

```text
Mã kịch bản: M1 / M2 / M3
Mã yêu cầu chi tiết:
Phiên bản yêu cầu:
Cách đáp ứng: Sẵn có / Cấu hình / Tùy chỉnh / Chưa đáp ứng
Phiên bản và gói sản phẩm đề xuất:
Mô tả cách đáp ứng theo từng tiêu chí:
Phụ thuộc: bản quyền / cấu hình / tích hợp / bên thứ ba / dữ liệu
Giới hạn, ngoại lệ và phần chưa đáp ứng:
Công việc của nhà cung cấp:
Công việc yêu cầu bên mua thực hiện:
Thời gian triển khai và mốc có thể kiểm tra:
Tham chiếu dòng chi phí trong RFQ:
Bằng chứng đính kèm: mã tệp, phiên bản, mục hoặc mốc trong bản ghi
Các nội dung cần chạy lại:
```

Mẫu này tránh tình trạng một yêu cầu được hứa ở phần kỹ thuật nhưng bị loại khỏi báo giá. Ví dụ, nếu M3 cần dịch vụ chuyển đổi riêng, nhà cung cấp phải chỉ rõ dịch vụ đó có nằm trong phí rời hệ thống hay không.

## 7. Cấu trúc một RFP có thể sử dụng

Một hồ sơ gọn nhưng đủ thường gồm các phần sau:

### 7.1. Bối cảnh, mục tiêu và vai trò

Nêu vấn đề cần giải quyết, phạm vi hai chi nhánh, 100 người dùng và 50.000 hồ sơ. Ghi rõ đầu mối tiếp nhận làm rõ theo quy trình mua sắm. Phân biệt người soạn yêu cầu, người xác nhận bằng chứng và người ra quyết định.

### 7.2. Phạm vi đề xuất và ranh giới trách nhiệm

Yêu cầu mô tả việc nào nằm trong sản phẩm, việc nào cần cấu hình, tùy chỉnh hoặc dịch vụ bên ngoài. Với M3, phải biết ai chuẩn bị tệp xuất, ai cung cấp ánh xạ, ai vận hành nhập thử và ai xác nhận đủ dữ liệu.

Nếu phụ thuộc vào hệ thống khác, yêu cầu nêu giao diện, đầu vào/đầu ra và bên chịu trách nhiệm. Không chấp nhận câu “bên mua tự xử lý” mà không xác định công việc, điều kiện và tác động chi phí.

### 7.3. Danh mục yêu cầu có mã

Đưa ma trận M1–M3 và mã chi tiết vào phụ lục có phiên bản. Mỗi tiêu chí bắt buộc phải có kết quả mong đợi và phương pháp kiểm tra. Những câu hỏi chưa chốt phải được phân biệt với yêu cầu đã phê duyệt.

### 7.4. Quy cách trả lời và demo

Quy định biểu mẫu, cách phân loại đáp ứng, phiên bản sản phẩm và bằng chứng cần nhận. Dùng cùng bộ dữ liệu, tiêu chí đạt và điều kiện cho cả ba bên.

Ghi rõ rằng slide, tài liệu tính năng và cam kết là thông tin hỗ trợ; chúng không thay thế một bước chạy bắt buộc. Nếu có phép kiểm tra lại, phải áp dụng điều kiện và hạn nộp thống nhất theo quy trình đã công bố.

### 7.5. Liên kết báo giá và tổng chi phí

RFQ dùng cùng phạm vi 100 tài khoản trong 36 tháng, có di chuyển dữ liệu một lần, hỗ trợ và bàn giao khi kết thúc. RFP yêu cầu nhà cung cấp liên kết mỗi phần phụ thuộc đến dòng báo giá tương ứng, nêu phí một lần, phí năm, phí rời hệ thống, khoản loại trừ và thuế tách riêng.

Bài này không tính điểm lựa chọn. Điều quan trọng ở bước lập RFP là không để ba bên báo giá cho ba phạm vi khác nhau rồi đưa chúng vào cùng một bảng so sánh.

### 7.6. Điều kiện đánh giá, bàn giao và nghiệm thu

Nêu rõ đạt cả M1–M3 mới vào nhóm xếp hạng. Các trọng số chấm điểm sau vòng bắt buộc phải được công bố và kiểm soát phiên bản. Phân tích độ nhạy sau này không phải lý do tự thay trọng số dùng ra quyết định.

Yêu cầu nhà cung cấp đưa ra sản phẩm bàn giao, cách xác nhận và trách nhiệm xử lý sai lệch. Phần này là đầu vào cho mua hàng và hợp đồng; bản thân lời trả lời RFP chưa thay thế điều khoản cuối cùng được phê duyệt.

## 8. Từ câu trả lời đến biên bản demo

### 8.1. Không gộp “đã trình bày” với “đã đạt”

Giả sử bên B chỉ đưa slide mô tả M2. Cách ghi phù hợp là:

| Trường | Ghi nhận |
|---|---|
| Mã | M2, gồm các tiêu chí gộp đúng, tách người đề nghị/duyệt và từ chối gộp sai |
| Đã nhận | Slide và cam kết về cơ chế phê duyệt |
| Đã chứng minh | Chưa có bước chạy trên B01, B03, N02 để xác nhận các tiêu chí M2 |
| Cần kiểm tra lại | Chạy đầy đủ các nhánh, đối chiếu số khách/tương tác và nhật ký |
| Kết luận vòng hiện tại | M2 chưa được chứng minh đạt; B chưa đủ điều kiện vào nhóm xếp hạng |

Không dùng điểm kỹ thuật cao hay giá thấp của B để bù cho điều kiện bắt buộc chưa được chứng minh. Nếu một vòng kiểm tra lại được phép và B sau đó đạt, việc thay đổi kết luận phải kèm bằng chứng mới và tuân theo quy trình chung, không sửa ngược biên bản cũ thành “đã đạt ngay từ đầu”.

### 8.2. Mẫu phiếu demo

```text
Mã yêu cầu / mã kịch bản:
Phiên bản RFP và phiên bản sản phẩm:
Người thao tác, vai trò và quyền:
Dữ liệu đầu, trạng thái trước khi chạy:
Các bước thực hiện:
Kết quả mong đợi:
Kết quả thực:
Bằng chứng: tệp xuất / nhật ký / bản ghi / ảnh / biên bản nhập thử
Người xác nhận:
Kết luận: Đạt / Không đạt / Chưa đủ bằng chứng
Sai lệch và nội dung cần kiểm tra lại:
```

Người xác nhận phải đọc được bằng chứng tương ứng. Một đường dẫn đến thư mục chung không đủ nếu không biết tệp nào chứng minh bước nào. Trong bài tập dùng dữ liệu giả lập; khi áp dụng thật cần kiểm soát quyền truy cập bằng chứng và chỉ chia sẻ dữ liệu được phép dùng cho đánh giá.

## 9. Quản lý làm rõ mà không làm lệch cuộc so sánh

Một câu hỏi tốt từ nhà cung cấp có thể làm lộ điểm mơ hồ trong yêu cầu. Cách xử lý không phải trả lời riêng rồi để các bên hiểu khác nhau.

Duy trì nhật ký làm rõ theo mẫu:

| Mã làm rõ | Liên kết | Câu hỏi | Trả lời chính thức | Ảnh hưởng | Phiên bản áp dụng |
|---|---|---|---|---|---|
| CL-01 | M2-R03 | Dùng chung số liên hệ có đủ để gộp không? | Không. N02 mang TV21 và không được gộp nhầm với nhóm TV20 | Làm rõ ca từ chối; không thay dữ liệu thử | Ghi phiên bản RFP và bản giải đáp |
| CL-02 | M3-R01 | “Đủ dữ liệu” có bao gồm dấu vết gộp và duyệt không? | Có khóa cũ, tương tác, lịch sử gộp và phê duyệt; phải đối chiếu sau nhập thử | Làm rõ tệp xuất và bằng chứng cần bàn giao | Ghi phiên bản RFP và bản giải đáp |

Phát cùng một phiên bản giải đáp cho A, B, C. Nếu câu trả lời thực sự thay đổi phạm vi, tiêu chí đạt hoặc công việc phải báo giá, phải có phê duyệt và bản sửa đổi chính thức; không chỉ ghi một câu trong email rồi giữ nguyên hồ sơ gốc.

Các bản trả lời và bằng chứng phải chỉ ra phiên bản yêu cầu đang áp dụng. Một demo đạt theo yêu cầu cũ không tự động đạt theo yêu cầu vừa được sửa.

## 10. Chuyển yêu cầu RFP sang nghĩa vụ có thể nghiệm thu

RFP có giá trị lâu dài khi những kết quả được chứng minh đi tiếp được vào hợp đồng và nghiệm thu.

Với M2, chuỗi truy vết có thể viết:

```text
M2-R02: không tự duyệt
  → dòng trả lời RFP về cơ chế tách người đề nghị và người duyệt
  → ca thử TC-M2-SELF: người đề nghị thử duyệt, bị từ chối
  → nhật ký thể hiện người, đối tượng, hành động và kết quả
  → tiêu chí nghiệm thu M2-R02 trong phụ lục được phê duyệt
  → biên bản nghiệm thu dẫn đến đúng ca thử và bằng chứng
```

Nếu nâng cấp hoặc tùy chỉnh sau demo, cần xác định những ca nào phải chạy lại. Không dùng kết quả từ một cấu hình thử khác để mặc nhiên nghiệm thu môi trường bàn giao.

Với M3, **một ví dụ cam kết giả lập để thảo luận**, chưa phải nghĩa vụ đã được chốt, là:

> Bàn giao đủ dữ liệu trong hai ngày làm việc kể từ khi xác nhận yêu cầu xuất.

Để dùng được câu này, bên mua và nhà cung cấp còn phải thống nhất thế nào là xác nhận yêu cầu, lịch ngày làm việc, gói dữ liệu, kênh bàn giao và cách xử lý tệp thiếu. Bằng chứng đo gồm thời điểm xác nhận, thời điểm bàn giao và biên bản nhập thử do chủ dữ liệu xác nhận.

Giao tệp đúng hạn chưa đồng nghĩa M3 đạt nếu nhập thử mất khóa cũ hoặc không nối lại được lịch sử gộp. Điều kiện về thời gian và điều kiện đủ dữ liệu phải được kiểm tra riêng.

## 11. Thực hành: soạn phần RFP cho CRM hai chi nhánh

### Đề bài

Bạn là BA chuẩn bị hồ sơ cho đợt mua CRM giả lập nêu ở mục 3. Hãy dùng đúng 100 người dùng, 50.000 hồ sơ và bộ thử B01, B03, N02. Đây là đợt mua độc lập với bài Fit-Gap.

Nộp một phần RFP gồm:

1. Phạm vi, vai trò và điều kiện bắt buộc đạt M1–M3 trước xếp hạng.
2. Ma trận ít nhất sáu yêu cầu chi tiết, giữ liên kết với mã M1, M2, M3.
3. Biểu mẫu trả lời có bốn loại: sẵn có, cấu hình, tùy chỉnh, chưa đáp ứng; tách trạng thái bằng chứng.
4. Cách chạy demo, đối chiếu trước/sau, nhật ký từ chối và nhập thử dữ liệu rời hệ thống.
5. Hai dòng nhật ký làm rõ và cách phát hành cùng bản giải đáp cho ba bên.
6. Liên kết đến phạm vi RFQ 100 tài khoản trong 36 tháng, có di chuyển, hỗ trợ và bàn giao.
7. Cách chuyển M2 đến ca từ chối tự duyệt và biên bản nghiệm thu; cách ghi ví dụ cam kết M3 mà không coi là điều khoản đã ký.

Sau khi soạn, thêm tình huống: B chỉ trình bày slide M2. Ghi phần đã nhận, phần chưa chứng minh và kết luận vòng hiện tại. Không cần tính chi phí hay điểm tổng trong bài này.

### Tự đối chiếu

Chỉ đọc phần này sau khi hoàn thành bản nháp:

- M1 kiểm tra cả tìm kiếm và xuất dữ liệu. Trước gộp, nhân viên Bắc thấy đúng B01, B03; quản lý vùng thấy cả ba hồ sơ.
- M2 có ít nhất ba nhánh: gộp đúng bởi người khác có thẩm quyền, từ chối tự duyệt và từ chối gộp sai N02. Các nhánh âm không làm thay đổi dữ liệu.
- Sau gộp đúng B01 với B03, toàn bộ bộ thử còn hai khách và chín tương tác: bảy ở khách đã gộp, hai ở N02.
- M3 không chỉ là nút tải CSV. Cần kiểm tra đủ khóa cũ, tương tác, lịch sử gộp/phê duyệt và kết quả sau nhập thử.
- Mỗi mã có câu hỏi, kết quả mong đợi và bằng chứng cụ thể. Một tài liệu giới thiệu sản phẩm không thay bằng chứng chạy bắt buộc.
- B chưa chứng minh M2 nên chưa đủ điều kiện xếp hạng ở vòng hiện tại. Không lấy mức giá hay điểm kỹ thuật để bỏ qua điều kiện này.
- Bộ giải đáp có phiên bản chung cho cả ba bên; không trao cho một bên một cách hiểu riêng.
- Ví dụ “hai ngày làm việc” được ghi là cam kết giả lập cần thống nhất thêm, không giả vờ đã là nghĩa vụ hợp đồng.
- Mã M2-R02 đi được đến ca thử từ chối tự duyệt, bằng chứng nhật ký và dòng nghiệm thu tương ứng.

## 12. Checklist trước khi phát hành

- [ ] Mỗi yêu cầu có mã ổn định và phiên bản; thay đổi được ghi nhận.
- [ ] Câu hỏi yêu cầu nhà cung cấp trả lời theo M1–M3 và các tiêu chí chi tiết.
- [ ] Dữ liệu đầu, vai trò, thứ tự chạy và kết quả mong đợi không mâu thuẫn.
- [ ] Phân loại đáp ứng không bị dùng thay cho kết luận đã chứng minh.
- [ ] Mỗi phụ thuộc, tùy chỉnh và khoản loại trừ có nơi liên kết trong báo giá.
- [ ] Điều kiện qua vòng được công bố trước, tách khỏi tiêu chí chấm điểm.
- [ ] Có phiếu demo và cách lưu bằng chứng để người khác kiểm tra lại.
- [ ] Có quy trình làm rõ và phát hành chung phiên bản trả lời.
- [ ] Yêu cầu bàn giao dữ liệu rời hệ thống có bước nhập thử và người xác nhận.
- [ ] Kết quả cần thiết đã có đường nối sang phụ lục hợp đồng và nghiệm thu.

**Điểm cốt lõi:** RFP biến yêu cầu nghiệp vụ thành một giao diện làm việc chung giữa bên mua và nhà cung cấp. Mã truy vết chỉ hữu ích khi nó nối được từ điều cần đạt đến câu trả lời, bằng chứng và trách nhiệm bàn giao, không dừng ở một cột “Có/Không”.

