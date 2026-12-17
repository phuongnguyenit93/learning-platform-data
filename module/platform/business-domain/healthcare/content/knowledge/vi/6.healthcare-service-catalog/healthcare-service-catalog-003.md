# Đơn vị tính, số lượng và quy tắc làm tròn của từng dịch vụ

> **Trọng tâm bài học:** Đặc tả chuỗi từ số liệu thực hiện gốc, đơn vị nguồn và phiên bản quy tắc đến số lượng tính phí, thành tiền và trách nhiệm từng bên. **Nguyên tắc cốt lõi:** Làm tròn đúng bước, đúng phạm vi và giữ dữ liệu gốc; lịch hẹn trùng, gộp hồ sơ hoặc sửa kết quả không tự tạo thêm một lần tính phí.

## Mục tiêu học tập

- Phân biệt đơn vị đếm hoạt động, đơn vị tính tiền và đơn vị bên bảo hiểm chấp nhận.
- Đặc tả quy tắc số lượng theo từng dịch vụ, từng thời kỳ và phạm vi áp dụng.
- Tính toán từ số liệu gốc đến số lượng tính phí, thành tiền và phần của từng bên bằng dữ liệu giả lập.
- Thiết kế tình huống kiểm chứng số lẻ, ranh giới làm tròn, sự kiện trùng và điều chỉnh sau thu tiền.
- Xác định quyền nhập, xác nhận, phê duyệt và xem dấu vết để giải thích một dòng phí mà không mở toàn bộ hồ sơ sức khỏe.

## 1. Vì sao cùng một dịch vụ lại có nhiều con số?

Trong vận hành cơ sở y tế, câu “người bệnh sử dụng một dịch vụ” chưa đủ để tính viện phí. Một chỉ định có thể tạo nhiều lần thực hiện; một lần thực hiện có thể phát sinh nhiều mẫu hoặc nhiều tệp kết quả nhưng chỉ tính một lượt; một dịch vụ theo thời gian có thể tính theo bước 15 phút thay vì từng phút. Sai đơn vị hoặc sai thứ tự làm tròn có thể tạo khoản thu sai dù đơn giá được nhập đúng.

Bài học này tập trung vào cách phân tích danh mục dịch vụ: xác định đơn vị, ghi nhận các loại số lượng, chuyển đổi có kiểm soát, làm tròn và giải thích số tiền từng bên chịu. Đây là nội dung thuộc **BUSINESS_DOMAIN_HEALTHCARE**, nối danh mục với đặt lịch, tiếp nhận, lượt khám, chỉ định, kết quả và viện phí; không nhắc lại phương pháp BA cơ bản.

**Giới hạn:** mọi mã dịch vụ, giá, tỷ lệ và quy tắc trong bài đều là dữ liệu giả lập phục vụ phân tích hệ thống. Không phải bảng giá thực tế, quy định hóa đơn, chính sách bảo hiểm hay hướng dẫn chẩn đoán, điều trị. Đối với thuốc, bài chỉ xét đơn vị xuất kho, cấp phát và thanh toán theo danh mục được duyệt; không tính liều, không suy ra cách dùng cho người bệnh.

## 2. Xác định đúng đối tượng trước khi đếm

### 2.1. Không lấy số hồ sơ hay số kết quả thay cho số lượt dịch vụ

| Đối tượng | Vai trò trong bài toán số lượng | Không được mặc nhiên hiểu là |
|---|---|---|
| Hồ sơ người bệnh | Định danh chủ thể sử dụng dịch vụ | Một hồ sơ bằng một lượt khám hoặc một dịch vụ |
| Lịch hẹn | Dự kiến thời điểm, nguồn lực và dịch vụ | Dịch vụ đã thực hiện hoặc đã đủ điều kiện thu tiền |
| Lượt khám | Bối cảnh tiếp nhận và vận hành một đợt phục vụ | Một dòng viện phí duy nhất |
| Chỉ định | Yêu cầu dịch vụ trong lượt khám | Bằng chứng đã thực hiện đủ số lượng |
| Lần thực hiện | Sự kiện vận hành làm căn cứ xác nhận số lượng | Luôn tạo đúng một dòng thu độc lập |
| Kết quả | Sản phẩm đầu ra, có thể có nhiều phiên bản | Mỗi bản kết quả mới phải tính thêm một lần |
| Dòng tính phí | Áp dụng số lượng, đơn giá, quy tắc và bên chịu | Đồng nhất với khoản tiền người bệnh đã nộp |

Một dịch vụ xét nghiệm giả lập `XN-A` có một lần thực hiện, hai tệp đính kèm và hai phiên bản kết quả. Nếu đơn vị danh mục là `lượt`, số lượng tính phí vẫn có thể là 1. Việc sửa kết quả phải lưu vết phiên bản, nhưng không tự tăng số lượng dịch vụ. Nếu phải thực hiện lại, cần xác định đó là hoạt động nằm trong trách nhiệm của lần trước hay dịch vụ mới đủ điều kiện tính phí theo quy tắc đã được phê duyệt.

Ngược lại, một chỉ định ghi số lượng 2 chưa chứng minh đã thực hiện 2 lượt. Hệ thống cần phân biệt phần đã thực hiện, phần chưa thực hiện và phần bị hủy. Không dùng một trường `quantity` duy nhất cho mọi trạng thái.

### 2.2. Chuỗi truy nguyên tối thiểu

```mermaid
flowchart TD
    P["Hồ sơ người bệnh"] --> V["Lượt khám"]
    A["Lịch hẹn dự kiến"] -.-> V
    V --> O["Chỉ định"]
    O --> E["Lần thực hiện có mã ổn định"]
    E --> R["Kết quả và các phiên bản"]
    E --> S["Số liệu gốc và đơn vị nguồn"]
    S --> C["Xác nhận số lượng hợp lệ"]
    C --> B["Dòng tính phí"]
    Q["Quy tắc và giá phiên bản"] --> B
    B --> T["Phân bổ trách nhiệm từng bên"]
    T --> F["Thu tiền và đối chiếu"]
    F --> D["Điều chỉnh có tham chiếu gốc"]
```

Mũi tên nét đứt chỉ liên kết dự kiến khi có lịch hẹn; đó không phải bằng chứng đã thực hiện. Nhánh kết quả hỗ trợ truy nguyên, không phải nguồn đếm dòng phí độc lập.

Mỗi mắt xích cần mã ổn định. Khi gộp hai hồ sơ người bệnh trùng, thay đổi liên kết định danh không được tự tạo lại lần thực hiện hoặc dòng tính phí. Tương tự, gộp hai lịch hẹn trùng không có nghĩa là cộng hai số lượng dịch vụ dự kiến thành một khoản thu.

## 3. Thiết kế đơn vị tính trong danh mục

### 3.1. Một nhãn đơn vị chưa đủ

Tên như “lần”, “lượt”, “ca” hoặc “ngày” có thể được hiểu khác nhau giữa các bộ phận. Danh mục phải có mã đơn vị và định nghĩa đếm rõ ràng, thay vì chỉ lưu chuỗi hiển thị.

| Nhóm đơn vị | Ví dụ giả lập | Câu hỏi phải chốt |
|---|---|---|
| Đơn vị rời rạc | Lượt, lần, bộ | Có được số lẻ không? Một lần được nhận diện bằng sự kiện nào? |
| Đơn vị theo thời gian | Phút, giờ, ngày dịch vụ | Đếm thời gian thực tế, bước thời gian hay mốc ngày theo chính sách? |
| Đơn vị đo liên tục | Km của dịch vụ hỗ trợ vận chuyển nội bộ | Nguồn đo nào được chấp nhận? Độ chính xác đầu vào và bước tính phí là gì? |
| Đơn vị gói | Gói dịch vụ | Thành phần nào đã nằm trong gói? Khi nào được thu ngoài gói? |
| Đơn vị hàng hóa | Cái, hộp, đơn vị xuất kho được duyệt | Đơn vị kho và đơn vị thanh toán khác nhau thế nào? Có cho phép tách bao gói không? |

Ví dụ, `DAY-SVC` phải được định nghĩa là ngày lịch, mỗi khoảng 24 giờ hay một quy tắc khác đã duyệt. Không tự quy đổi `1 ngày = 24 giờ` chỉ vì tên hiển thị là “ngày”. Với đơn vị gói, số thành phần thực hiện không được tự chuyển thành số gói.

### 3.2. Tách đơn vị nguồn và đơn vị tính phí

Bản ghi dịch vụ nên thể hiện tối thiểu:

| Thuộc tính | Ý nghĩa |
|---|---|
| `service_code` | Mã dịch vụ ổn định, không lấy tên hiển thị làm khóa |
| `billing_unit_code` | Đơn vị dùng để nhân đơn giá |
| `source_unit_code` | Đơn vị dữ liệu gốc được phép tiếp nhận |
| `quantity_kind` | Rời rạc, thời lượng, đo liên tục hoặc gói |
| `allowed_scale` | Số chữ số thập phân được phép lưu cho dữ liệu ở bước tương ứng |
| `billing_step` | Bước số lượng tính phí, chẳng hạn 0,25 giờ |
| `conversion_rule` | Cách chuyển đơn vị, điều kiện và phiên bản |
| `minimum_rule`, `maximum_rule` | Ngưỡng và cách xử lý khi vượt hoặc dưới ngưỡng |
| `rounding_mode`, `rounding_scope` | Cách làm tròn và áp dụng trên lần thực hiện, nhóm hay dòng tính phí |
| `effective_from`, `effective_to`, `version` | Thời kỳ áp dụng và dấu vết phiên bản |

`allowed_scale = 2` không có nghĩa bước tính phí là 0,01. Giá trị 0,30 có hai chữ số thập phân nhưng không phải bội số của bước 0,25. Phải đặc tả riêng độ chính xác lưu trữ và bước hợp lệ.

Một số quy tắc thuộc danh mục dịch vụ chung; một số thuộc hợp đồng hoặc bảng giá cụ thể. Cần mô tả thứ tự ưu tiên khi chọn quy tắc. Không để hệ thống chọn ngẫu nhiên giữa “quy tắc chung” và “quy tắc của bên chi trả”.

### 3.3. Chuyển đổi phải đúng ngữ nghĩa

Chuyển phút sang giờ bằng tỷ lệ 60 phút/giờ là chuyển đổi đơn vị cùng đại lượng. Ngược lại, chuyển “mẫu” sang “lượt xét nghiệm” không phải phép chia đơn giản nếu một lượt có thể dùng nhiều mẫu. Đây là quan hệ nghiệp vụ cần quy tắc xác nhận.

Đối với hàng hóa cấp phát, có thể cần quan hệ bao gói như `1 hộp = 10 đơn vị xuất kho` trong một mã hàng giả lập. Quan hệ này chỉ có giá trị khi đúng mã hàng, quy cách và thời kỳ áp dụng. Nó không cho phép suy luận người bệnh được dùng bao nhiêu, cũng không có nghĩa mọi loại hàng đều được tách hộp. Nếu không có quy tắc chuyển đổi phù hợp, hệ thống phải chặn tính phí tự động và đưa vào xử lý ngoại lệ.

Khi đơn vị là rời rạc và không cho số lẻ, nhập 1,5 lượt là lỗi cần giải quyết tại nguồn. Không âm thầm làm tròn thành 2 lượt. Khi dữ liệu đo liên tục vượt độ chính xác cho phép, phải biết đó là số đo cần lưu nguyên bản hay đầu vào phải trả lại để sửa.

## 4. Mô hình số lượng theo vòng đời dịch vụ

Các đại lượng sau có thể khác nhau mà không mâu thuẫn:

| Đại lượng | Ví dụ ý nghĩa | Nguồn xác nhận |
|---|---|---|
| Số lượng dự kiến | Dịch vụ trên lịch hẹn | Hệ thống đặt lịch |
| Số lượng được chỉ định | Yêu cầu được tạo trong lượt khám | Chỉ định hợp lệ |
| Số lượng thực hiện gốc | 37 phút được ghi nhận | Sự kiện thực hiện, mốc bắt đầu/kết thúc |
| Số lượng được xác nhận | 37 phút sau kiểm tra dữ liệu | Bộ phận có thẩm quyền xác nhận |
| Số lượng tính phí | 0,75 giờ theo bước 15 phút | Quy tắc dịch vụ và giá được chọn |
| Số lượng bên chi trả chấp nhận | Phần được hợp đồng chấp nhận | Quy tắc quyền lợi hoặc kết quả đối chiếu |
| Số lượng điều chỉnh | Chênh lệch có dấu và lý do | Phiếu điều chỉnh được duyệt |

Không đổi số lượng đã thực hiện thành 0 chỉ vì bảo hiểm không chấp nhận thanh toán. Hoạt động vẫn đã xảy ra; cần ghi lý do không được chấp nhận và xác định ai chịu phần còn lại theo thỏa thuận. Cũng không mặc nhiên chuyển toàn bộ khoản bị từ chối sang người bệnh.

### Nguồn thời gian và khoảng tính phí

Với dịch vụ theo giờ, đặc tả cần nêu:

- Dùng thời điểm sự kiện thực tế hay thời điểm nhân viên nhập dữ liệu.
- Múi giờ, ngày đầy đủ và độ chính xác của mốc thời gian.
- Có loại trừ khoảng tạm dừng không; ai được xác nhận khoảng loại trừ.
- Hai khoảng trùng nhau của cùng dịch vụ, cùng nguồn lực được xử lý thế nào.
- Ranh giới khoảng thời gian có dùng quy ước `[bắt đầu, kết thúc)` để không đếm hai lần tại điểm nối hay không.
- Phạm vi cộng thời lượng trước khi làm tròn: từng lần thực hiện hay toàn bộ nhóm được phép gộp.

Ví dụ 23:50 ngày D đến 00:20 ngày D+1 là 30 phút nếu không có khoảng loại trừ. Không trừ riêng hai phần giờ trong ngày hoặc tự xem qua nửa đêm là hai đơn vị ngày dịch vụ. Mốc kết thúc sớm hơn bắt đầu khi xét cả ngày giờ là dữ liệu lỗi, không lấy trị tuyệt đối để biến thành thời lượng hợp lệ.

## 5. Bốn lớp làm tròn cần phân biệt

### 5.1. Làm tròn để hiển thị

Màn hình có thể hiện 2,35 km nhưng lưu số đo gốc 2,345 km. Nếu hợp đồng dùng số đo gốc để tính tiền, hiển thị 2,35 không được thay thế đầu vào tính toán. Giao diện nên có nhãn hoặc phần xem chi tiết giải thích số lượng gốc và số lượng tính phí.

Làm tròn hiển thị chỉ giúp đọc; không phải quyết định viện phí.

### 5.2. Chuẩn hóa đơn vị và làm tròn số lượng tính phí

Trước tiên kiểm tra dữ liệu, sau đó chuyển đổi theo quy tắc. Một quy tắc giả lập tính theo mỗi 15 phút bắt đầu có thể được biểu diễn:

```text
Điều kiện: dịch vụ đã đủ điều kiện tính phí, thời lượng dương.
Số bước = CEILING(thời lượng được xác nhận theo phút / 15)
Số lượng tính phí theo giờ = số bước × 0,25
```

Với 37 phút: `CEILING(37 / 15) = 3`, tương ứng `0,75 giờ`.

Không làm tròn 37/60 thành 0,62 giờ rồi mới tìm bước nếu việc làm tròn trung gian có thể đổi kết quả tại ranh giới. Nên tính trực tiếp từ số phút hoặc biểu diễn chính xác tỷ lệ trước khi áp dụng bước.

### 5.3. Làm tròn tiền của dòng dịch vụ

Sau khi xác định số lượng tính phí, mới nhân đơn giá và áp dụng thứ tự các khoản tăng giảm được phê duyệt. Trong các ví dụ của bài, không có thuế, giảm giá hoặc phụ phí; thành tiền thô bằng số lượng tính phí nhân đơn giá.

```text
Thành tiền thô = số lượng tính phí × đơn giá theo đúng đơn vị
Thành tiền dòng = làm tròn(thành tiền thô, đơn vị tiền, quy tắc tiền)
```

Một hệ thống thực tế phải có quy tắc riêng về thuế, giảm giá, phụ phí và cách thể hiện hóa đơn phù hợp yêu cầu áp dụng cho cơ sở. Không suy từ bài này rằng mọi khoản đều được tính hoặc làm tròn theo cùng một cách.

### 5.4. Làm tròn trách nhiệm của từng bên

Số tiền dòng đã xác lập còn phải phân bổ cho người bệnh, bên bảo hiểm hoặc bên bảo lãnh. Tỷ lệ phần trăm có thể tạo số lẻ. Phải xác định bên nào được tính trước, phần chênh lệch làm tròn được giao cho đâu và theo căn cứ nào.

“Làm tròn số lượng”, “làm tròn thành tiền” và “làm tròn phần bảo hiểm” là ba quy tắc khác nhau. Không dùng một thiết lập `round = true` để thay thế chúng.

### 5.5. Tên cách làm tròn và ranh giới

| Cách | Ý nghĩa với số không âm | Ví dụ về bước 0,25 |
|---|---|---|
| `CEILING` | Lấy bội số nhỏ nhất không thấp hơn số đầu vào | 0,26 → 0,50; 0,25 → 0,25 |
| `FLOOR` | Lấy bội số lớn nhất không cao hơn số đầu vào | 0,26 → 0,25 |
| `HALF_UP` | Lấy bội số gần nhất; đúng nửa bước thì tăng | 0,375 → 0,50 |
| Không làm tròn | Giữ độ chính xác được chấp nhận hoặc báo lỗi | Không được tự chọn một cách khác |

`HALF_UP` khác cách xử lý điểm giữa theo số chẵn. Chỉ ghi “làm tròn thông thường” là không đủ. Với tiền âm hoặc bút toán đảo, không tự suy từ quy tắc số dương: ưu tiên đảo đúng giá trị đã ghi nhận của giao dịch gốc hoặc áp dụng quy tắc điều chỉnh riêng đã được phê duyệt.

Số bước nhỏ nhất và số lượng tối thiểu cũng là hai khái niệm khác nhau. Ví dụ giả lập: bước 0,25 giờ nhưng tối thiểu 0,50 giờ cho mỗi lần thực hiện đủ điều kiện. Năm phút tạo một bước 0,25 giờ, sau đó áp dụng tối thiểu thành 0,50 giờ. Dịch vụ chưa thực hiện không được tự tính 0,50 giờ chỉ vì danh mục có mức tối thiểu.

Cần ghi rõ thứ tự: kiểm tra điều kiện → xác định thời lượng → làm tròn theo bước → áp dụng tối thiểu. Nếu có tối đa, phải nêu đó là giới hạn nhập liệu, hạn mức bên chi trả hay trần tính phí. Không cắt bỏ phần vượt mà không lưu lại và không giải thích ai chịu.

## 6. Sản phẩm mẫu: từ số gốc đến viện phí

Tất cả ví dụ dưới đây độc lập trừ nơi nói rõ dùng cùng dữ kiện. Đơn vị tiền là VND giả lập; quy ước làm tròn tiền của bài là `HALF_UP` đến 1 đồng. Đây là lựa chọn minh họa, không khẳng định quy định thanh toán thực tế.

### 6.1. Ba dịch vụ với ba cách xác định số lượng

| Mã | Dịch vụ giả lập | Dữ liệu được xác nhận | Quy tắc số lượng | Đơn giá |
|---|---|---|---|---|
| `DV-LUOT` | Dịch vụ tính theo lượt | 1 lần thực hiện hợp lệ | Chỉ số nguyên; 1 lần = 1 lượt | 120.000 đồng/lượt |
| `DV-GIO` | Dịch vụ sử dụng nguồn lực theo giờ | 37 phút | Mỗi 15 phút bắt đầu = 0,25 giờ; không mức tối thiểu thêm | 80.000 đồng/giờ |
| `DV-KM` | Hỗ trợ vận chuyển nội bộ theo quãng đường | 2,345 km | `HALF_UP` về bước 0,01 km trước khi nhân giá | 1.950 đồng/km |

Kết quả:

| Mã | Số lượng tính phí | Thành tiền thô | Thành tiền dòng |
|---|---:|---:|---:|
| `DV-LUOT` | 1 lượt | 1 × 120.000 = 120.000 | 120.000 |
| `DV-GIO` | 3 × 0,25 = 0,75 giờ | 0,75 × 80.000 = 60.000 | 60.000 |
| `DV-KM` | 2,35 km | 2,35 × 1.950 = 4.582,50 | 4.583 |

Nếu ba dòng này cùng thuộc một bảng kê hợp lệ, tổng theo cách làm tròn từng dòng là **184.583 đồng**. Không lấy số hiển thị đã làm tròn của bước khác làm đầu vào mới.

Với `DV-KM`, số đo gốc 2,345 và số lượng tính phí 2,35 phải cùng truy nguyên được. Nếu quy tắc khác yêu cầu giữ 2,345 để nhân giá rồi chỉ làm tròn tiền, kết quả sẽ là `2,345 × 1.950 = 4.572,75 → 4.573`. Hai cách chênh 10 đồng vì là hai chính sách khác nhau, không phải lỗi cộng trừ. Hệ thống phải áp dụng đúng chính sách được chọn, không tùy ý đổi để giảm hoặc tăng tiền.

### 6.2. Phạm vi gộp làm thay đổi kết quả

Giả sử hai lần thực hiện độc lập, mỗi lần 16 phút, giá 80.000 đồng/giờ, bước 15 phút bắt đầu:

- Nếu quy tắc là **mỗi lần thực hiện**: mỗi lần thành 0,50 giờ; tổng 1,00 giờ, tương ứng 80.000 đồng.
- Nếu hợp đồng cho phép **gộp đúng hai lần này trong cùng nhóm rồi làm tròn**: 32 phút thành 0,75 giờ, tương ứng 60.000 đồng.

Phạm vi gộp cần khóa bằng các tiêu chí như cùng dịch vụ, cùng người sử dụng, cùng lượt khám, cùng bên chi trả, cùng thời kỳ giá và cùng nhóm được phép gộp. Không gộp chỉ vì tên dịch vụ giống nhau. Không tách một lần thực hiện thành nhiều dòng để áp dụng mức tối thiểu nhiều lần.

Làm tròn tiền cũng có khác biệt tương tự. Hai dòng độc lập, mỗi dòng 0,50 giờ với giá giả lập 2.001 đồng/giờ:

- Làm tròn từng dòng: `1.000,50 → 1.001`; tổng hai dòng = 2.002 đồng.
- Cộng tiền thô rồi làm tròn một lần: `1.000,50 + 1.000,50 = 2.001` đồng.

Bảng kê, hóa đơn và báo cáo phải cùng sử dụng một phạm vi đã quy định hoặc thể hiện rõ khoản chênh lệch được hạch toán. Không để màn hình dùng tổng tiền thô còn bản in cộng tiền đã làm tròn.

### 6.3. Phần bảo hiểm chấp nhận không nhất thiết bằng toàn bộ giá dịch vụ

Dùng riêng dòng `DV-KM` thành tiền 4.583 đồng. Giả định hợp đồng học tập quy định:

- Giá trị thuộc phạm vi được xét thanh toán: 3.000 đồng.
- Bảo hiểm chịu 70% của 3.000 đồng, tức 2.100 đồng.
- Người bệnh chịu 30% của 3.000 đồng là 900 đồng, cộng 1.583 đồng ngoài phạm vi, tổng 2.483 đồng.

Đối chiếu: `2.100 + 2.483 = 4.583`.

Không tính `4.583 × 70%` khi cơ sở áp dụng tỷ lệ chỉ là 3.000 đồng. Cần giữ riêng giá trị được chấp nhận, tỷ lệ, giới hạn và lý do loại trừ. Mọi khoản chuyển sang người bệnh đều phải có căn cứ quyền lợi hoặc thỏa thuận tương ứng.

### 6.4. Nhiều bên chi trả và số dư làm tròn

Một dòng độc lập có giá trị 10.005 đồng, ba bên chịu 70%, 20% và phần còn lại. Quy tắc giả lập đã được duyệt là: làm tròn phần bên A, làm tròn phần bên B, sau đó giao số dư cho bên C.

```text
A = HALF_UP(10.005 × 70%) = HALF_UP(7.003,50) = 7.004
B = HALF_UP(10.005 × 20%) = 2.001
C = 10.005 - 7.004 - 2.001 = 1.000
Tổng = 10.005
```

Nếu tính riêng 10% của C rồi cũng `HALF_UP`, C sẽ là 1.001 và tổng thành 10.006. Phải có quy tắc giải quyết 1 đồng chênh lệch, không giấu trong số lượng dịch vụ. Cách giao số dư nêu trên chỉ hợp lệ khi đúng thỏa thuận; không mặc định người bệnh luôn gánh số dư. Nếu số dư âm hoặc làm vượt trần của một bên, dừng phân bổ tự động và xử lý theo quy tắc ngoại lệ.

### 6.5. Ví dụ hoàn chỉnh: đặc tả một dòng phí và điều chỉnh có lưu vết

**Bối cảnh và đầu vào:** Cơ sở giả lập tiếp nhận hồ sơ `P-01` theo lịch `AP-01`, mở lượt khám `V-01` và chỉ định `O-01` cho `DV-GIO`. Lịch `AP-02` được xác minh là bản đặt trùng của `AP-01`, chưa có lần thực hiện riêng và được xử lý theo quyền của bộ phận đặt lịch. Chỉ có lần thực hiện `EX-01`, sự kiện xác nhận `EV-01`, từ 08:00 đến 08:37 ngày 20/06/2030, múi giờ `+07:00`, không tạm dừng.

Đây là nhánh minh họa cụ thể cho dòng 37 phút, không cộng vào ba dòng ở mục 6.1. Quy tắc `Q1` dùng mốc bắt đầu thực hiện, tính từng lần theo mỗi 15 phút bắt đầu, không thêm tối thiểu; giá `G1` là 80.000 đồng/giờ. Thỏa thuận giả lập `PAY1` chấp nhận toàn bộ dòng: bảo hiểm chịu 70% làm tròn tới đồng, người bệnh chịu phần còn lại. Người bệnh đã nộp 18.000 đồng, bảo hiểm chưa thanh toán.

**Sản phẩm đầu ra: bảng đặc tả và dấu vết nghiệm thu.** Các mã dưới đây là mã nội bộ của tình huống, không phải một tài nguyên FHIR hoàn chỉnh.

| Thành phần | Giá trị và ràng buộc được chốt |
|---|---|
| Chuỗi liên kết | `P-01 → V-01 → O-01 → EX-01 → LINE-01`; lịch đặt trùng không sinh `EX-02` |
| Số liệu nguồn | Giữ `37 phút`, hai mốc thời gian, mã nguồn gửi và người xác nhận; không đổi thành 45 phút |
| Khóa chống tính trùng | Nguồn gửi + `EV-01` định danh sự kiện; cùng mã nhưng khác nội dung phải báo xung đột, không ghi đè âm thầm |
| Quy tắc áp dụng | Lưu `Q1`, `G1`, `PAY1`; `CEILING(37/15) × 0,25 = 0,75 giờ` |
| Dòng gốc `LINE-01` | `0,75 × 80.000 = 60.000 đồng`; bảo hiểm 42.000, người bệnh 18.000 |
| Trạng thái sau thu ban đầu | Người bệnh đã nộp 18.000; phải thu bảo hiểm 42.000; chưa có khoản phải hoàn |
| Đề nghị sửa nguồn `REQ-01` | Có bằng chứng một đoạn thời gian bị nhập trùng; đề nghị thời lượng hợp lệ là 22 phút, giữ nguyên bản ghi cũ |
| Phê duyệt điều chỉnh `ADJ-01` | Tính lại theo `Q1/G1/PAY1`: 0,50 giờ, 40.000 đồng; bảo hiểm 28.000, người bệnh 12.000 |
| Chênh lệch có tham chiếu | Gắn `ADJ-01` với `LINE-01`: tổng -20.000; phải thu bảo hiểm -14.000; phải hoàn người bệnh 6.000 |
| Kết thúc đối chiếu | Chỉ sau giao dịch hoàn 6.000 thành công mới đánh dấu đã hoàn; thu ròng người bệnh 12.000 + phải thu bảo hiểm 28.000 = 40.000 |

Đầu ra nghiệm thu phải xác định cả trường hợp thường lẫn ngoại lệ, không chỉ trả một số tiền:

| Mã | Given: dữ kiện đã có | When: thao tác | Then: kết quả quan sát được |
|---|---|---|---|
| AC1 | Chỉ có `AP-01/AP-02`, chưa có lần thực hiện | Xử lý đặt trùng | Không tạo dòng phí thực hiện; giữ quan hệ lịch gốc và lịch trùng |
| AC2 | `EX-01`, 37 phút được xác nhận, đủ điều kiện | Chốt lần đầu | Một dòng gốc `LINE-01`, 0,75 giờ, 60.000 đồng; hai phần 42.000 và 18.000 |
| AC3 | `EV-01` đã xử lý thành công | Nguồn gửi lại cùng mã, cùng dữ kiện | Trả về dòng đã có; không thêm dòng gốc hoặc khoản thu |
| AC4 | `LINE-01` đã chốt và thu người bệnh | Nhận sửa nguồn 22 phút chưa được duyệt | Giữ nghĩa vụ hiện tại 60.000; chờ duyệt, không tự hoàn tiền |
| AC5 | `REQ-01` được người có quyền phê duyệt | Ghi `ADJ-01` một lần | Giữ dòng gốc và một điều chỉnh; ròng 40.000, phải thu bảo hiểm 28.000, phải hoàn 6.000 |
| AC6 | `ADJ-01` đã ghi nhận | Gửi lại cùng đề nghị hoặc thu ngân sửa số liệu nguồn | Không tạo hoàn lần hai; từ chối thao tác sửa nguồn ngoài quyền |
| AC7 | Hai hồ sơ được xác minh trùng, không có lần thực hiện mới | Gộp hồ sơ hoặc phát hành kết quả phiên bản 2 | Giữ một `EX-01`, một dòng gốc và điều chỉnh hiện có; lưu ánh xạ định danh và liên kết phiên bản kết quả |

**Bốn lựa chọn thiết kế và lý do:**

1. Tách số lượng nguồn, số lượng tính phí và số lượng điều chỉnh vì 37 phút là bằng chứng, còn 0,75 giờ là kết quả của quy tắc; ghi đè sẽ mất khả năng giải thích.
2. Khóa theo sự kiện thực hiện thay vì hồ sơ hoặc lịch hẹn vì định danh có thể được gộp và lịch có thể bị đặt trùng, nhưng không làm tăng hoạt động đã cung cấp.
3. Lưu phiên bản quy tắc và tính lại trạng thái hợp lệ trước khi lấy chênh lệch vì quy tắc mới hoặc việc làm tròn riêng 15 phút chênh lệch có thể tạo số tiền sai.
4. Tách đề nghị, phê duyệt và giao dịch hoàn vì bộ phận thực hiện xác nhận dữ kiện, viện phí đối chiếu phần từng bên, thu ngân xử lý tiền theo quyền. Thu ngân chỉ thấy tham chiếu và dữ kiện cần cho thanh toán, không mặc nhiên thấy nội dung kết quả chuyên môn.

**Nhánh biên bổ sung:** Nếu `EV-01` gửi lại nhưng mang 22 phút thay vì 37 phút, đó không phải lần thực hiện mới và cũng chưa phải điều chỉnh được duyệt. Hệ thống đưa sự kiện vào hàng đợi xung đột, giữ bản gốc, người đề nghị và bằng chứng; chỉ đi qua `REQ-01/ADJ-01` khi đúng quyền. Nếu thiếu đơn vị nguồn hoặc phiên bản quy tắc, chưa được tự tạo dòng tiền; phải giải quyết thiếu dữ liệu trước. Khi sửa kết quả phiên bản 2, chỉ lưu mã bản trước, bản mới, lý do, người sửa, người duyệt và thời điểm theo quyền; không tự đổi số lượng tính phí.

## 7. Chọn đúng phiên bản quy tắc và giữ khả năng giải thích

### 7.1. Thời điểm hiệu lực phải được nêu đích danh

Các thời điểm có thể khác nhau: tạo lịch hẹn, tạo chỉ định, thực hiện, xác nhận hoàn thành, chốt bảng kê và xuất chứng từ. Đặc tả phải chọn thời điểm quyết định giá và quy tắc, đồng thời nêu ngoại lệ. Không mặc nhiên lấy ngày hệ thống hiện tại khi mở lại hóa đơn cũ.

Ví dụ giả lập:

- `DV-GIO`, phiên bản Q1: bước 15 phút, hiệu lực đến trước 01/07/2030.
- Phiên bản Q2: bước 30 phút, hiệu lực từ 01/07/2030.
- Cơ sở trong tình huống chọn thời điểm bắt đầu thực hiện làm mốc áp dụng.

Một lần thực hiện bắt đầu trước mốc chuyển phiên bản không tự đổi sang Q2 chỉ vì nhân viên hoàn tất nhập liệu sau mốc. Nếu dịch vụ kéo dài qua mốc, cần quy tắc rõ: giữ một phiên bản theo mốc đã chọn hay tách các khoảng. Bài không mặc định phương án nào đúng cho mọi cơ sở.

### 7.2. Lưu dấu vết tính toán

Một dòng tính phí đủ khả năng giải thích nên lưu hoặc truy nguyên được:

- Mã lần thực hiện, chỉ định, lượt khám và định danh người bệnh liên quan.
- Số liệu gốc, đơn vị nguồn, nguồn gửi và thời điểm sự kiện.
- Các khoảng bị loại trừ, số lượng sau xác nhận, người xác nhận.
- Quy tắc chuyển đổi, bước làm tròn, mức tối thiểu và phạm vi gộp.
- Số lượng tính phí, đơn vị tính phí, đơn giá, phiên bản giá và phiên bản quy tắc.
- Thành tiền trước/sau làm tròn và phần chênh lệch.
- Cơ sở phân bổ, số tiền từng bên chịu và trạng thái đối chiếu.
- Quan hệ với chứng từ gốc, lần điều chỉnh, lý do và người phê duyệt.

Không cần đưa toàn bộ thông tin hồ sơ hoặc nội dung kết quả chuyên môn vào nhật ký tính tiền. Chỉ lưu các tham chiếu và thuộc tính cần thiết; áp dụng quyền truy cập phù hợp. Bản chụp dữ kiện tính toán không được trở thành bản sao lan truyền dữ liệu nhạy cảm ngoài mục đích viện phí.

## 8. Hủy dịch vụ và điều chỉnh sau thu tiền

### 8.1. Chưa phát sinh nghĩa vụ thu khác với đã thu

Nếu chỉ định bị hủy trước thực hiện và chưa chốt thu, hệ thống có thể cập nhật dòng dự kiến theo quy trình được phép. Nếu đã ghi nhận doanh thu, công nợ, chứng từ hoặc thu tiền, không sửa trực tiếp số lượng cũ để làm mất dấu giao dịch.

Cần phân biệt:

1. Hủy phần dịch vụ chưa thực hiện.
2. Sửa số liệu nguồn nhập sai của dịch vụ đã thực hiện.
3. Điều chỉnh quyền lợi bên chi trả.
4. Hoàn tiền đã thu thừa.
5. Sửa kết quả chuyên môn nhưng không đổi nghĩa vụ tính phí.

Mỗi loại có căn cứ và thẩm quyền khác nhau. Việc sửa kết quả không phải quyền tự động sửa viện phí; việc hoàn tiền không được tự xóa kết quả hoặc lịch sử thực hiện.

### 8.2. Ví dụ hủy dịch vụ đã thu một phần từ người bệnh

Một dịch vụ giả lập chưa thực hiện có dòng phí 120.000 đồng. Theo phân bổ đã ghi nhận, bên bảo lãnh chịu 80.000 đồng chưa thanh toán; người bệnh chịu 40.000 đồng và đã nộp đủ. Cơ sở phê duyệt hủy toàn bộ dòng, không có phí hủy.

Kết quả nghiệp vụ cần có:

- Dòng điều chỉnh giảm tổng nghĩa vụ 120.000 đồng, tham chiếu dòng gốc.
- Giảm công nợ bên bảo lãnh 80.000 đồng; không ghi là đã hoàn tiền mặt cho bên này.
- Tạo khoản phải hoàn cho người bệnh 40.000 đồng, sau đó ghi nhận hoàn thành khi tiền thực sự được trả.
- Lưu lý do, phê duyệt và các chứng từ liên quan theo quy trình của cơ sở.

Không hoàn 120.000 đồng cho người bệnh khi người bệnh chỉ nộp 40.000 đồng. Không coi “đã hủy chỉ định” đồng nghĩa “đã hoàn tiền”.

### 8.3. Ví dụ sửa thời lượng làm đổi số lượng tính phí

Dòng `DV-GIO` ban đầu có thời lượng xác nhận 37 phút, số lượng tính phí 0,75 giờ, thành tiền 60.000 đồng. Sau kiểm tra có bằng chứng nhập trùng một đoạn thời gian, thời lượng hợp lệ được điều chỉnh thành 22 phút. Đây là sửa dữ liệu nguồn có phê duyệt, không phải xóa thời gian dịch vụ thực sự đã cung cấp.

Theo cùng phiên bản giá và quy tắc của dòng gốc:

```text
Trước: CEILING(37 / 15) × 0,25 = 0,75 giờ → 60.000 đồng
Sau:   CEILING(22 / 15) × 0,25 = 0,50 giờ → 40.000 đồng
Chênh lệch thành tiền = 40.000 - 60.000 = -20.000 đồng
```

Không lấy 15 phút chênh lệch rồi áp dụng một lần mức tối thiểu như một dịch vụ mới. Cách xác định chênh lệch là tính lại trạng thái hợp lệ theo quy tắc gốc rồi so với giá trị đã ghi nhận.

Nếu tình huống này có phân bổ cố định 70% bên bảo hiểm và 30% người bệnh trên toàn bộ dòng:

| Bên | Trước điều chỉnh | Sau điều chỉnh | Chênh lệch |
|---|---:|---:|---:|
| Bảo hiểm | 42.000 | 28.000 | -14.000 |
| Người bệnh | 18.000 | 12.000 | -6.000 |
| Tổng | 60.000 | 40.000 | -20.000 |

Nếu người bệnh đã nộp 18.000 đồng nhưng bảo hiểm chưa trả, khoản phải hoàn cho người bệnh là 6.000 đồng; 14.000 đồng còn lại là giảm khoản phải thu bảo hiểm. Nếu có hạn mức, số tiền cố định hoặc nhiều bên chi trả, phải tính lại theo quy tắc phân bổ của giao dịch, không mặc nhiên chia chênh lệch theo tỷ lệ này.

Một lần điều chỉnh được gửi lại phải trả về cùng kết quả, không tạo thêm khoản hoàn lần hai. Bản gốc và các điều chỉnh phải đối chiếu được về trạng thái ròng hiện tại.

## 9. Kiểm soát dữ liệu và quyền thao tác

### 9.1. Những điều kiện cần được hệ thống bảo vệ

| Điều kiện | Cách kiểm soát theo nghiệp vụ |
|---|---|
| Thiếu số lượng | Không tự thay bằng 0 hoặc 1; yêu cầu bổ sung hoặc dùng mặc định đã được định nghĩa rõ cho dịch vụ |
| Số lượng bằng 0 | Phân biệt chưa thực hiện, miễn phí và dữ liệu sai; không tự áp dụng mức tối thiểu |
| Số lượng âm ở giao dịch thông thường | Từ chối; số âm chỉ thuộc luồng điều chỉnh có tham chiếu |
| Sai đơn vị hoặc không có quy đổi | Chặn tự tính, đưa vào ngoại lệ; không đoán theo tên |
| 1,5 lượt trong dịch vụ chỉ nhận số nguyên | Trả lỗi để sửa nguồn, không làm tròn âm thầm |
| Số lượng lớn bất thường | Cảnh báo hoặc chặn theo ngưỡng đã duyệt, giữ dấu vết; không tự cắt ngắn |
| Sự kiện thực hiện gửi trùng | Nhận diện bằng mã sự kiện/khóa nghiệp vụ ổn định và không tính thêm |
| Chỉ định hoặc hóa đơn đang được sửa đồng thời | Kiểm tra phiên bản để tránh ghi đè số lượng đã chốt |
| Giá và đơn vị không tương thích | Không nhân “phút” với giá “đồng/giờ” khi chưa chuyển đổi |
| Nhóm có các phiên bản quy tắc khác nhau | Không gộp trước khi xác định được quy tắc áp dụng |

Số lẻ nên được biểu diễn bằng kiểu số thập phân chính xác hoặc tỷ lệ nguyên phù hợp. Không dựa vào sai số số thực nhị phân để quyết định một giá trị có vừa vượt ranh giới hay không. Dấu phẩy, dấu chấm và dấu phân cách hàng nghìn phải được xử lý theo giao diện xác định; chuỗi nhập mơ hồ không được tự diễn giải thành một số lượng khác.

Không dùng “thêm một epsilon” tùy ý để chữa sai số vì có thể làm thay đổi quy tắc tiền tại ranh giới. Nếu nguồn đo có dung sai, dung sai đó cần được phê duyệt và biểu diễn như một quy tắc riêng.

### 9.2. Tách quyền cấu hình, xác nhận, thu và phê duyệt

| Vai trò giả lập | Quyền phục vụ bài toán | Giới hạn quan trọng |
|---|---|---|
| Quản trị danh mục được phân công | Đề xuất đơn vị, bước làm tròn, thời kỳ hiệu lực | Không tự sửa giao dịch đã chốt để khớp cấu hình mới |
| Bộ phận thực hiện | Ghi dữ liệu nguồn, đề nghị sửa thời lượng hoặc số lượng | Không tùy ý đổi đơn giá hay phần bên chi trả |
| Người duyệt cấu hình | Phê duyệt phiên bản và phạm vi áp dụng | Cần thấy tác động đến dịch vụ, bảng giá, bên chi trả |
| Thu ngân | Xem dòng phí, thu và xử lý hoàn theo quyền | Không sửa dữ liệu thực hiện hoặc nội dung kết quả để thay tiền |
| Bộ phận viện phí/bảo hiểm | Kiểm tra phần được chấp nhận và đối chiếu | Không xóa lịch sử sử dụng dịch vụ khi bị từ chối chi trả |
| Kiểm soát nội bộ | Xem chuỗi tính toán và lịch sử theo phạm vi được cấp | Không mặc nhiên được xem toàn bộ kết quả chuyên môn |

Danh sách trên là mô hình học tập, không áp đặt sơ đồ tổ chức. Điểm cần bảo vệ là người tạo thay đổi không mặc nhiên tự phê duyệt thay đổi làm giảm thu hoặc tăng hoàn, và quyền xem thông tin phục vụ thanh toán không đồng nghĩa quyền xem mọi dữ liệu sức khỏe.

### 9.3. Bất biến đối chiếu

Các điều kiện sau giúp phát hiện lỗi vận hành:

- Đơn vị tính phí của số lượng phải trùng với mẫu số đơn vị của đơn giá.
- Với quy tắc bước cố định, số lượng tính phí phải thuộc các bội số được phép sau khi áp dụng đầy đủ điều kiện.
- Tổng trách nhiệm của các bên phải bằng thành tiền phải phân bổ sau điều chỉnh hợp lệ.
- Tiền đã thu, tiền cần thu và công nợ là các đại lượng khác nhau; không cộng lẫn để ra doanh thu.
- Một sự kiện nguồn không bị tính trùng chỉ vì gửi lại, gộp hồ sơ hay sửa phiên bản kết quả.
- Dòng đã chốt giữ được phiên bản quy tắc gốc; thay đổi danh mục không âm thầm viết lại lịch sử.
- Chênh lệch do làm tròn phải giải thích được, không được giấu bằng việc sửa số lượng gốc.

## 10. Bộ tình huống kiểm chứng với dữ liệu giả lập

### 10.1. Các ca ranh giới tối thiểu

Áp dụng `DV-GIO`: thời lượng tính bằng phút nguyên, bước 15 phút bắt đầu, giá 80.000 đồng/giờ, không thêm mức tối thiểu. Chỉ các lần thực hiện đủ điều kiện mới được tính phí.

| Đầu vào | Kết quả mong đợi | Lỗi cần phát hiện |
|---|---|---|
| Chưa có thời lượng | Chưa đủ dữ liệu tính phí | Tự tính 1 lượt hoặc tự điền 0 |
| 0 phút, chưa thực hiện | Không phát sinh phí theo quy tắc ví dụ | Áp dụng một bước tối thiểu không tồn tại |
| 1 phút | 0,25 giờ; 20.000 đồng | Làm tròn xuống 0 |
| 15 phút | 0,25 giờ; 20.000 đồng | Tăng thành 0,50 tại đúng ranh giới |
| 16 phút | 0,50 giờ; 40.000 đồng | Chỉ hiển thị 0,27 rồi tính như số lượng hợp lệ |
| 30 phút | 0,50 giờ; 40.000 đồng | Làm tròn thêm một bước |
| 31 phút | 0,75 giờ; 60.000 đồng | Gộp nhầm với lần khác hoặc dùng bước cũ |
| -1 phút | Lỗi dữ liệu nguồn | Lấy trị tuyệt đối để tính tiền |
| Sự kiện 16 phút gửi lại cùng mã | Vẫn một lần, 40.000 đồng | Phát sinh hai dòng tổng 80.000 |

Với quy tắc `DV-KM` làm tròn số lượng `HALF_UP` về 0,01 km, cần kiểm tra ít nhất `2,344 → 2,34`, `2,345 → 2,35`, `2,346 → 2,35`. Kiểm tra này tách khỏi kiểm tra làm tròn tiền sau phép nhân.

Kiểm chứng kết hợp thêm: cùng một lịch hẹn được tạo trùng nhưng chưa có lần thực hiện; gộp hồ sơ người bệnh sau thu; cập nhật kết quả phiên bản 2; đổi đơn vị hoặc quy tắc giữa hai kỳ; hủy đã thu nhưng chưa hoàn; điều chỉnh bị gửi lại. Mỗi ca phải chỉ rõ số dòng phí, số lượng và trạng thái tài chính mong đợi, không chỉ ghi chung “xử lý thành công”.

## Lỗi thường gặp và cách sửa

| Lỗi và biểu hiện sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng một `quantity` cho cả lịch hẹn, chỉ định và viện phí | Lấy kế hoạch làm bằng chứng thực hiện; lịch trùng có thể làm tăng phí dù chưa cung cấp dịch vụ | Tách số lượng dự kiến, chỉ định, xác nhận và tính phí; chỉ tạo phí khi đạt điều kiện của dịch vụ |
| Coi có hai chữ số thập phân là đã đúng bước | Nhầm độ chính xác lưu trữ với tập giá trị hợp lệ; 0,30 giờ không thuộc bước 0,25 giờ | Kiểm tra riêng `allowed_scale` và `billing_step`; sai: nhận 0,30, đúng: báo không đúng bước thay vì tự chữa số nguồn |
| Làm tròn hiển thị rồi lấy số màn hình để tính tiền | Mất số liệu gốc hoặc áp dụng hai lần làm tròn; cùng một lượt có thể cho tiền khác nhau giữa các màn hình | Lưu nguồn và số tính phí riêng, dùng quy tắc phiên bản làm đầu vào tính; với `DV-KM` lưu cả 2,345 và 2,35 |
| Tự gộp hai lần thực hiện để áp dụng tối thiểu một lần | Thay đổi phạm vi quy tắc và làm thiếu hoặc tăng thu | Khóa phạm vi gộp đã duyệt; `MIN-H` có tối thiểu mỗi lần thì hai lần 5 phút phải tính 80.000, không phải 40.000 đồng |
| Lấy toàn bộ giá dòng nhân tỷ lệ bảo hiểm hoặc làm tròn mọi phần độc lập | Sai cơ sở quyền lợi, tổng phần các bên có thể lệch thành tiền | Lưu cơ sở được chấp nhận và bên nhận số dư theo thỏa thuận; dòng 4.583 trong mục 6.3 cho bảo hiểm 2.100, người bệnh 2.483 đồng |
| Hủy chỉ định là xóa dòng cũ hoặc báo ngay đã hoàn | Mất lịch sử và có thể hoàn cả phần bên bảo lãnh chưa trả | Ghi giảm nghĩa vụ có tham chiếu; với ví dụ 120.000, giảm phải thu bảo lãnh 80.000 và chỉ tạo phải hoàn người bệnh 40.000; chờ xác nhận hoàn thực tế |
| Tạo lại phí khi đồng bộ kết quả sửa, gộp hồ sơ hoặc gửi lại sự kiện | Dùng mã bản kết quả hay định danh mới làm khóa thu; mất kiểm soát giao dịch trùng | Giữ mã lần thực hiện và dòng gốc, ánh xạ định danh cũ/mới, khóa sự kiện và đề nghị điều chỉnh; kiểm thử gửi lại không thêm phí hoặc hoàn |

## Bài thực hành

Không cộng các bài độc lập dưới đây thành một hóa đơn.

**Bài A — Ranh giới theo thời gian.** Một lần `DV-GIO` đủ điều kiện thực hiện có thời lượng 46 phút. Bước 15 phút bắt đầu, giá 80.000 đồng/giờ. Xác định số lượng tính phí và thành tiền. Có được lưu đè thời lượng nguồn thành 60 phút không?

**Bài B — Tối thiểu và phạm vi.** Dịch vụ `MIN-H` có bước 0,25 giờ, mức tối thiểu 0,50 giờ **cho mỗi lần thực hiện**, giá 80.000 đồng/giờ. Có hai lần độc lập, mỗi lần 5 phút. Tính tổng tiền. Nếu tự gộp thành một lần 10 phút, sai khác bao nhiêu?

**Bài C — Đơn vị rời rạc.** `DV-LUOT` chỉ nhận số nguyên. Một tích hợp gửi số lượng 1,5 lượt, không có lần thực hiện được xác nhận giải thích con số này. Nhân viên đề nghị làm tròn thành 2 cho nhanh. Ghi phản hồi lỗi, trạng thái dòng phí và hành động tiếp theo của bộ phận xử lý nguồn.

**Bài D — Phân bổ chi trả.** Dòng dịch vụ thành tiền 10.005 đồng. Theo thỏa thuận giả lập, bên A chịu 70% và được làm tròn `HALF_UP` tới đồng; người bệnh chịu phần còn lại. Tính hai phần. Vì sao không tính riêng và làm tròn 30% rồi cộng?

**Bài E — Hủy sau thu.** Dịch vụ chưa thực hiện đã chốt phí 120.000 đồng: bảo lãnh 80.000 đồng chưa thanh toán, người bệnh 40.000 đồng đã nộp. Hủy toàn bộ được phê duyệt, không phí hủy. Ghi các khoản giảm nghĩa vụ và khoản phải hoàn, đồng thời nêu điều kiện để được báo “đã hoàn tiền”.

**Bài F — Sửa kết quả và gộp hồ sơ.** Một lần `XN-A` đã thu theo 1 lượt có hai tệp kết quả. Sau đó có bản sửa kết quả và hai hồ sơ của cùng người bệnh được gộp. Không có lần thực hiện mới. Lập bảng kiểm chứng ba thao tác: sửa kết quả, gộp hồ sơ và gửi lại sự kiện tính phí sau gộp. Với từng thao tác, ghi số dòng phí gốc, số lượng tính phí, có hay không khoản thu mới và dấu vết cần kiểm tra.

<details>
<summary>Đáp án gợi ý cho Bài thực hành A–F</summary>

**A.** `CEILING(46/15) = 4` bước; `4 × 0,25 = 1,00 giờ`; thành tiền 80.000 đồng. Giữ thời lượng nguồn 46 phút, số lượng tính phí 1,00 giờ và quy tắc chuyển đổi. Không sửa dữ liệu gốc thành 60 phút vì sẽ làm sai bằng chứng thực hiện.

**B.** Mỗi lần: một bước 0,25 giờ rồi áp dụng tối thiểu thành 0,50 giờ, tương ứng 40.000 đồng. Hai lần tổng 80.000 đồng. Nếu gộp sai thành 10 phút rồi áp dụng tối thiểu một lần, chỉ còn 40.000 đồng, thấp hơn 40.000 đồng. Không gộp khi phạm vi quy tắc là mỗi lần thực hiện.

**C.** Không tự làm tròn. Trả lỗi “Số lượng 1,5 không hợp lệ với đơn vị lượt chỉ nhận số nguyên”, giữ sự kiện lỗi để truy nguyên và chưa tạo dòng phí từ sự kiện này. Bộ phận có quyền phải sửa/đối soát tại nguồn rồi gửi dữ liệu hợp lệ. Chỉ tạo dòng tính phí khi có dữ liệu hợp lệ; 2 lượt là một khẳng định nghiệp vụ mới chưa có bằng chứng.

**D.** A chịu `HALF_UP(7.003,50) = 7.004`; người bệnh chịu `10.005 - 7.004 = 3.001`; tổng 10.005 đồng. Nếu làm tròn độc lập 30%, `3.001,50 → 3.002`, tổng sẽ thành 10.006 đồng. Cần đúng cơ chế phần còn lại đã được thỏa thuận.

**E.** Giảm nghĩa vụ 120.000 đồng, gồm giảm công nợ bảo lãnh 80.000 và tạo khoản phải hoàn người bệnh 40.000. Chỉ báo đã hoàn khi có xác nhận giao dịch hoàn tiền thành công theo phương thức và quy trình được phép. Không dùng trạng thái hủy chỉ định làm bằng chứng hoàn.

**F.** Không tạo thêm lượt nếu không có sự kiện tính phí mới hợp lệ. Kiểm tra mã lần thực hiện, mã dòng phí, quan hệ phiên bản kết quả và ánh xạ định danh trước/sau gộp. Giữ lịch sử sửa kết quả và gộp hồ sơ; bảo đảm việc đồng bộ lại các sự kiện không sinh dòng thu trùng.

| Thao tác | Dòng phí gốc / số lượng | Khoản thu mới | Dấu vết cần kiểm tra và lý do |
|---|---|---|---|
| Sửa kết quả | Vẫn 1 dòng / 1 lượt | Không | Bản cũ, bản mới, lý do, người sửa/duyệt, thời điểm; thay nội dung đầu ra không chứng minh có thực hiện mới |
| Gộp hồ sơ | Vẫn 1 dòng / 1 lượt | Không | Ánh xạ hồ sơ cũ/mới và người phê duyệt; đổi định danh không thay nghĩa vụ đã thu |
| Gửi lại sau gộp | Vẫn 1 dòng / 1 lượt | Không | Khóa sự kiện, mã thực hiện, mã dòng phí và kết quả xử lý cũ; bảo đảm khóa không phụ thuộc duy nhất vào mã hồ sơ vừa đổi |

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số lượng được chỉ định không đủ làm căn cứ khẳng định số lượng thực hiện?
2. `allowed_scale = 2` khác `billing_step = 0,25` ở điểm nào?
3. Khi số trên màn hình đã được làm tròn, có thể luôn dùng nó làm đầu vào tính phí không? Vì sao?
4. Điều gì có thể sai nếu dòng phí cũ được tính lại bằng phiên bản quy tắc hiện hành mỗi lần mở bảng kê?
5. Bảo hiểm từ chối một phần chi trả có làm số lượng thực hiện giảm đi và tự động chuyển toàn bộ phần đó sang người bệnh không?
6. Vì sao quyền xử lý hoàn tiền không nên đồng nghĩa với quyền sửa nguồn thời lượng hoặc quyền xem toàn bộ kết quả chuyên môn?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Chỉ định ghi yêu cầu, còn thực hiện là sự kiện đã xảy ra và được xác nhận. Dịch vụ có thể mới thực hiện một phần hoặc bị hủy, nên cần dữ kiện thực hiện chứ không sao chép số lượng chỉ định.
2. `allowed_scale` giới hạn số chữ số thập phân lưu ở bước tương ứng; `billing_step` quy định bội số hợp lệ. Giá trị 0,30 có thể đạt độ chính xác hai chữ số nhưng không thuộc bước 0,25, nên hai kiểm tra không thay thế nhau.
3. Không. Hiển thị có thể bỏ bớt chữ số chỉ để đọc; dữ liệu đầu vào tính phí phải là số nguồn hoặc số đã chuẩn hóa đúng quy tắc được chọn. Lấy số hiển thị không đúng bước sẽ vô tình đổi chính sách hoặc làm tròn hai lần.
4. Có thể thay nghĩa vụ lịch sử dù không có sửa dữ kiện hợp lệ. Phải giữ mốc chọn và phiên bản gốc, chỉ ghi điều chỉnh theo thẩm quyền, để bảng kê và chứng từ đã chốt giải thích được qua thời gian.
5. Không. Thực hiện và quyền lợi là hai lớp khác nhau; phải giữ số lượng đã thực hiện, lý do từ chối và xác định bên chịu theo thỏa thuận. Từ chối chi trả tự nó không phải bằng chứng người bệnh đã đồng ý chịu phần đó.
6. Vì nguồn, phê duyệt và tiền là các trách nhiệm khác nhau. Thu ngân cần dữ kiện đủ đối chiếu và chứng từ hoàn, không cần quyền thay bằng chứng thực hiện hay mở dữ liệu sức khỏe ngoài mục đích; tách quyền giúp giảm sửa sai và lạm quyền.

</details>

## Checklist nghiệm thu

- [ ] Mỗi mã dịch vụ có định nghĩa đơn vị đếm, đơn vị nguồn và đơn vị tính phí; không suy từ nhãn “lần”, “ngày” hoặc “gói”.
- [ ] Có điều kiện xác nhận đủ tính phí, phân biệt số lượng dự kiến, chỉ định, thực hiện và bên chi trả chấp nhận.
- [ ] Quy tắc chỉ rõ độ chính xác, bước, tối thiểu, tối đa và phạm vi gộp; thử được đúng ranh giới và đúng nửa bước.
- [ ] Thiếu, 0, âm, sai đơn vị và số lẻ với đơn vị rời rạc đều có kết quả xác định; không tự sửa nguồn để thu tiền.
- [ ] Số nguồn và số lượng tính phí cùng truy nguyên được; không lấy số hiển thị thay cho dữ kiện tính toán khi chưa có quy tắc.
- [ ] Mốc chọn phiên bản giá/quy tắc được lưu, có ca kiểm thử qua mốc hiệu lực và mở lại dòng cũ không đổi nghĩa vụ âm thầm.
- [ ] Tổng phần các bên bằng thành tiền dòng; có căn cứ cơ sở quyền lợi, phần ngoài phạm vi và bên nhận số dư làm tròn.
- [ ] Ca đặt trùng lịch chưa thực hiện không sinh phí; gộp hồ sơ, sửa kết quả và gửi lại cùng sự kiện không làm tăng số lần hoặc tiền thu.
- [ ] Hủy sau thu và sửa nguồn đã chốt tạo điều chỉnh tham chiếu dòng gốc; tách giảm công nợ, phải hoàn và đã hoàn thực tế.
- [ ] Quyền nhập, xác nhận, duyệt và xử lý tiền được kiểm tra; dấu vết có lý do, thời điểm, tác nhân và tham chiếu nhưng không sao chép toàn bộ kết quả sức khỏe.

## 11. Cách chốt yêu cầu cho một dịch vụ cụ thể

Trước khi đưa dịch vụ vào vận hành, người phân tích cần có câu trả lời cụ thể cho chuỗi câu hỏi sau, kèm ví dụ số liệu của chính dịch vụ đó:

1. Đếm cái gì: chỉ định, lần thực hiện, mẫu, khoảng thời gian hay gói? Sự kiện nào xác nhận đủ điều kiện tính phí?
2. Đơn vị nguồn, đơn vị lưu trữ và đơn vị tính phí là gì? Quan hệ nào là chuyển đơn vị, quan hệ nào cần phê duyệt nghiệp vụ?
3. Có số lẻ không? Bước tính phí, mức tối thiểu, giới hạn và cách xử lý vượt giới hạn thế nào?
4. Làm tròn ở bước nào, theo cách nào, trong phạm vi nào? Giá trị đúng ranh giới và đúng nửa bước cho kết quả gì?
5. Dùng thời điểm nào để chọn phiên bản giá và quy tắc? Dịch vụ qua thời điểm đổi phiên bản được xử lý ra sao?
6. Thành tiền được phân bổ cho những bên nào, trên cơ sở nào? Ai chịu phần ngoài phạm vi và số dư làm tròn?
7. Khi hủy, sửa dữ liệu nguồn hoặc bị từ chối chi trả, cần điều chỉnh những khoản nào? Khoản phải hoàn khác gì khoản đã hoàn?
8. Ai có quyền nhập, sửa, duyệt và xem? Dữ kiện nào cần lưu để truy nguyên mà không mở rộng quyền xem hồ sơ sức khỏe?
9. Những khóa nào ngăn tính phí hai lần khi gửi lại sự kiện, đặt lịch trùng, gộp hồ sơ hoặc sửa kết quả?

Một đặc tả tốt không dừng ở “đơn vị: giờ; số lượng: số thập phân”. Nó phải giải thích được vì sao **37 phút trở thành 0,75 giờ, tại sao số tiền là 60.000 đồng, ai chịu khoản đó và điều gì thay đổi khi dữ kiện được sửa**. Khi chuỗi giải thích này nhất quán, danh mục mới thực sự hỗ trợ vận hành, viện phí và đối chiếu quyền lợi thay vì chỉ là danh sách tên dịch vụ.

## Tài liệu tham khảo

Các nguồn dưới dùng để tra mô hình dữ liệu, đơn vị và thuật ngữ làm tròn, không xác lập giá dịch vụ, quyền lợi bảo hiểm hoặc quy tắc hóa đơn tại Việt Nam. Mọi tỷ lệ, bước tính và cách phân bổ trong bài vẫn là giả lập; cơ sở phải chốt quy tắc áp dụng riêng trước vận hành.

1. [HL7 FHIR R5: ChargeItem](https://hl7.org/fhir/R5/chargeitem.html)
   - Tra cách mô tả dữ kiện cung cấp dịch vụ, số lượng, liên kết lượt khám và sự khác nhau giữa dữ kiện phục vụ tính phí với giao dịch tiền thực tế.
2. [HL7 FHIR R5: ChargeItemDefinition](https://hl7.org/fhir/R5/chargeitemdefinition.html)
   - Tra thuộc tính và quy tắc để xác định khả năng tính phí, giá và phiên bản; mô hình cần được đặc tả thêm cho hệ thống danh mục áp dụng.
3. [HL7 FHIR R5: Datatypes, mục Quantity và Money](https://hl7.org/fhir/R5/datatypes.html)
   - Tra cấu trúc giá trị, đơn vị hiển thị, mã/hệ mã của số lượng và kiểu dữ liệu tiền; không coi một chuỗi nhãn đơn vị là đủ cho tích hợp.
4. [UCUM: The Unified Code for Units of Measure, Specification](https://ucum.org/ucum)
   - Tra ngữ nghĩa và cách mã hóa đơn vị đo để trao đổi giữa hệ thống; mã đơn vị đo không thay cho quy tắc đếm lượt, gộp gói hoặc điều kiện tính phí.
5. [Oracle Java SE 21: RoundingMode](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/RoundingMode.html)
   - Tra khác biệt giữa `CEILING`, `FLOOR`, `HALF_UP` và `HALF_EVEN`, đặc biệt ở điểm giữa và khi có số âm; đây là thuật ngữ kỹ thuật, không phải chính sách viện phí.
