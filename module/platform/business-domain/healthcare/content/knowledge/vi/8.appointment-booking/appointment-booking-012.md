# Thực hành hai kênh cùng đặt một chỗ bằng dữ liệu lịch giả lập

> **Trọng tâm:** Dùng worksheet trên giấy để xác định kết quả nghiệp vụ khi hai ý định đặt lịch hợp lệ cùng muốn một suất có sức chứa bằng một. **Nguyên tắc cốt lõi:** Đầu ra phải thống nhất giữa phân bổ chỗ, thông báo cho từng bên, quyền truy cập và sổ thu/hoàn tiền; chỉ xác nhận có chỗ khi có quyết định phân bổ hợp lệ, không suy ra từ số kênh hoặc số tiền đã thu. Toàn bộ nhân vật, ký hiệu, chính sách và số tiền dưới đây là giả lập.

Bài thực hành thuộc phạm vi phân tích vận hành cơ sở y tế, không phân tích chẩn đoán, điều trị hay mức độ ưu tiên lâm sàng. Người học không cần mở ứng dụng, gửi thông điệp kỹ thuật, viết mã hoặc thao tác trên hệ thống thật. Từ “cùng đặt” chỉ việc **hai ý định được xét trong cùng một bộ tình huống trên giấy**; bài không mô tả cách tạo tranh chấp trên phần mềm hoặc tái hiện lỗi kỹ thuật.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt hai ý định đặt lịch độc lập với việc người bệnh liên hệ lại về cùng một ý định.
2. Chứng minh suất có sức chứa một chỉ có một lịch hẹn được xác nhận và phân bổ vào đó.
3. Ghi rõ điều kiện để thông báo “đã đặt thành công”, thay vì coi màn hình hiển thị còn chỗ hoặc chứng từ thu tiền là xác nhận.
4. Lập bảng quyết định quyền theo vai trò và theo người bệnh, không lộ thông tin của người đang giữ suất.
5. Đối chiếu lịch hẹn với chứng từ thu, khoản phải hoàn và nghĩa vụ tài chính giả lập của người bệnh, bên bảo hiểm.
6. Xử lý ngoại lệ bằng quyết định có căn cứ, người chịu trách nhiệm và dấu vết, không xóa dữ liệu bất lợi để làm đẹp báo cáo.

## 1. Sản phẩm cần nộp

**Bộ sản phẩm BA:** một bảng phân loại ý định; một bảng phân bổ cuối; hai thông báo riêng cho hai kênh; một ma trận quyền; một bảng thu/hoàn theo từng ca; danh sách sai lệch cần xử lý. Chỉ sử dụng bảng giấy hoặc tài liệu học tập trống, không cần bảng tính có công thức hay môi trường kiểm thử.

## 2. Chốt phạm vi và thuật ngữ trước khi điền bảng

### 2.1. Các đối tượng không được đánh đồng

| Đối tượng | Ý nghĩa trong bài | Điều không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Danh tính giả lập P-A hoặc P-B đã được xác minh cho mục đích đặt lịch | Hai người dùng chung số liên hệ không mặc nhiên là cùng người; không tự gộp hồ sơ |
| Suất lịch | S-A, đại diện một bộ nguồn lực và một vị trí trong lịch giả lập | Còn chỗ trên bản hiển thị không phải cam kết phân bổ |
| Ý định đặt lịch | Mong muốn của một người bệnh đặt một lịch cho một nhu cầu đã xác định | Mỗi lần liên hệ không nhất thiết là một ý định mới |
| Lịch hẹn | Cam kết sắp xếp đã được xác nhận, có tham chiếu và liên kết người bệnh, suất | Lịch hẹn chưa chứng minh người bệnh đã đến hoặc dịch vụ đã được thực hiện |
| Lượt khám | Đối tượng ghi nhận quá trình tiếp nhận và cung cấp dịch vụ theo quy tắc cơ sở | Bài này không tự tạo lượt khám khi mới xác nhận lịch |
| Chỉ định và kết quả | Các đối tượng nghiệp vụ riêng nếu phát sinh ở quy trình chuyên môn khác | Không tạo chỉ định hoặc kết quả để chứng minh đặt lịch thành công |
| Chứng từ thu/hoàn | Bằng chứng của một sự kiện tài chính giả lập | Thu tiền không tự tạo quyền giữ suất; hủy lịch không đồng nghĩa đã hoàn tiền |

FHIR phân biệt thông tin cuộc hẹn dự kiến với thông tin lượt tương tác cung cấp dịch vụ. Encounter có thể tồn tại ở trạng thái dự kiến, nên bài không khẳng định mọi cơ sở chỉ được tạo lượt khám sau khi người bệnh đến. **Quy ước riêng của bài** là chưa tạo lượt khám trong phạm vi đặt lịch. [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html), [HL7 FHIR R4: Encounter](https://hl7.org/fhir/R4/encounter.html).

### 2.2. Ba câu hỏi phải trả lời riêng

- **Có đủ điều kiện được đặt không?** Kiểm tra người bệnh, người đại diện nếu có, phạm vi kênh và loại suất.
- **Đã được phân bổ chỗ chưa?** Căn cứ sổ phân bổ được chỉ định làm nguồn quyết định trong tình huống, không căn cứ một bản hiển thị cũ.
- **Tài chính đang ở trạng thái nào?** Xác minh thực thu, khoản giữ trước, hoàn tiền và nghĩa vụ từng bên bằng chứng từ riêng.

Một ý định hợp lệ vẫn có thể không được phân bổ vì hết chỗ. Một người đã nộp tiền nhưng chưa có lịch hẹn xác nhận vẫn cần xử lý sai lệch. Không dùng kết quả của câu hỏi này thay câu trả lời cho câu hỏi khác.

## 3. Bộ dữ kiện giả lập và chính sách của bài

### 3.1. Lịch, người bệnh và nguồn lực

Không có cơ sở, tài khoản, người bệnh hoặc lịch thật trong bộ dữ kiện.

| Hạng mục | Giá trị giả lập |
|---|---|
| Cơ sở | CS-HOC, một cơ sở chỉ tồn tại trong bài học |
| Dịch vụ | DV-HOC, dùng để thực hành đăng ký lịch; không có nội dung chuyên môn |
| Bộ nguồn lực | NL-1, một bộ nguồn lực được quản lý chung cho cả hai kênh |
| Suất chính | S-A, sức chứa 1; chưa có lịch hẹn hoặc giữ chỗ nào ở đầu ca |
| Suất thay thế | S-B, sức chứa 1; chưa có lịch hẹn; chỉ được giới thiệu nếu người bệnh muốn |
| Kênh thứ nhất | Cổng tự phục vụ giả lập, tiếp nhận ý định của P-A |
| Kênh thứ hai | Quầy đăng ký giả lập, tiếp nhận ý định của P-B |
| P-A và P-B | Hai người bệnh giả lập khác nhau, không phải hai hồ sơ của một người |
| Quan hệ hai suất | S-A và S-B không trùng lịch sử dụng nguồn lực trong giả định bài học |

Không cần gán ngày giờ cụ thể. S-A và S-B chỉ là nhãn dùng trên worksheet. Hai kênh nhìn thấy cùng thông tin ban đầu “S-A còn một chỗ”, nhưng đó là dữ liệu quan sát, chưa phải kết quả phân bổ.

### 3.2. Quy tắc đã được chấp nhận cho bài thực hành

| Quy tắc | Nội dung |
|---|---|
| QT-01: Sức chứa | S-A có tối đa một lịch hẹn được xác nhận đang chiếm suất; không cho đặt vượt sức chứa |
| QT-02: Phân bổ | Người học nhận thẻ quyết định phân bổ do giảng viên cung cấp, không tự chọn người thắng theo kênh hoặc theo tiền đã thu |
| QT-03: Xác nhận | Chỉ thông báo thành công khi có lịch hẹn đã xác nhận và được ghi nhận phân bổ trong sổ lịch có thẩm quyền |
| QT-04: Liên hệ lại | Cùng ý định đã xác minh thì trả lại kết quả hiện có; không sinh thêm lịch hẹn, khoản thu hoặc nghĩa vụ tài chính |
| QT-05: Hết chỗ | Giữ kết quả “chưa được phân bổ”; có thể mời chọn S-B, không tự chuyển người bệnh sang S-B |
| QT-06: Quyền | Mỗi người chỉ nhận thông tin của chính mình; nhân viên chỉ xem, quyết định theo phạm vi được giao |
| QT-07: Thu tiền | Ca chuẩn chỉ thu khoản giữ trước sau khi lịch được xác nhận; ca có thu khi chưa xác nhận là ngoại lệ cần đối soát |
| QT-08: Hủy | Chỉ hủy theo yêu cầu hợp lệ hoặc quyết định được phép; giải phóng suất sau khi hủy được ghi nhận chính thức |
| QT-09: Hoàn | Hủy hợp lệ hoặc thu khi không có chỗ được hoàn toàn bộ khoản đã thu trong bài; hoàn tiền có bằng chứng và trạng thái riêng |
| QT-10: Dấu vết | Giữ lịch sử quyết định, quyền, liên kết thu/hoàn và lý do điều chỉnh; không xóa bản cũ để che sai lệch |

Thẻ phân bổ cố định giúp cả lớp có một kết quả đối chiếu. Bài **không đánh giá thuật toán hoặc phương thức chọn người nhận suất**. Nếu chưa có thẻ thì ghi “chưa đủ căn cứ phân bổ”, không đoán. Trong dự án thật, chính sách phân bổ phải do chủ nghiệp vụ có thẩm quyền chốt và công bố phù hợp; không mặc nhiên ưu tiên cổng, quầy, người đã trả tiền hoặc một vai trò có quyền xem lịch.

FHIR Slot mô tả khoảng có thể dùng để đặt lịch và cho phép mô hình nhiều chỗ trong một số trường hợp. Vì vậy, “một suất bằng một lịch hẹn” ở đây là **quy tắc sức chứa riêng của bộ đề**, không phải quy tắc chung áp dụng cho mọi dịch vụ y tế. [HL7 FHIR R4: Slot](https://hl7.org/fhir/R4/slot.html).

### 3.3. Giả định tài chính chung

Tất cả số tiền là VND giả lập, không phải bảng giá, cam kết thanh toán hoặc quyền lợi bảo hiểm ngoài đời.

| Thành phần | Số tiền | Cách sử dụng trong bài |
|---|---:|---|
| Giá dịch vụ dự kiến | 500.000 | Thông tin tham khảo cho một lần cung cấp dịch vụ; chưa ghi nhận dịch vụ đã thực hiện |
| Phần người bệnh dự kiến chịu | 200.000 | Theo phương án giả lập đã được xác nhận cho mục đích bài học |
| Phần bên bảo hiểm dự kiến chịu | 300.000 | Chỉ là phân bổ dự kiến; chưa lập yêu cầu thanh toán bảo hiểm |
| Khoản giữ trước do người bệnh nộp | 100.000 | Khoản đã thu cần quản lý riêng, không phải toàn bộ giá dịch vụ |
| Dịch vụ đã thực hiện trong bài | 0 | Không ghi nhận doanh thu dịch vụ hoặc khoản đòi bảo hiểm từ việc đặt lịch |

Phân bổ dự kiến khớp: **200.000 + 300.000 = 500.000**. Khoản người bệnh nộp trước 100.000 nằm trong phần dự kiến 200.000 của người bệnh, không cộng thêm vào giá 500.000. Nếu dịch vụ sau này được thực hiện đúng giả định thì phần người bệnh còn lại dự kiến là 100.000; bài này chưa phát sinh khoản phải thu đó.

Đối với khoản giữ trước, worksheet dùng tên “nghĩa vụ còn giữ/hoàn cho người nộp”. Đây là phân loại phục vụ phân tích nghiệp vụ, không thay thế hướng dẫn hạch toán, thuế hoặc quy định bảo hiểm của một cơ sở thực tế.

## 4. Phiếu ý định: phân biệt tranh một chỗ và liên hệ lại

Phát cho người học bảng sau. Các quan hệ “cùng ý định” hoặc “khác ý định” đã được xác minh trong bộ dữ kiện; không yêu cầu người học suy đoán bằng tên hay số điện thoại.

| Phiếu | Người bệnh | Kênh | Nội dung đã xác minh | Quyền đã xác minh |
|---|---|---|---|---|
| I-A | P-A | Cổng | Muốn một lịch DV-HOC tại S-A | P-A đặt cho chính mình |
| I-B | P-B | Quầy | Muốn một lịch DV-HOC tại S-A | Nhân viên quầy được hỗ trợ P-B sau khi xác minh |
| I-A-NHAC | P-A | Quầy | Chỉ hỏi lại kết quả của I-A; không yêu cầu thêm lịch | Liên kết với I-A đã được xác minh đúng người |
| I-KHAC | P-A | Quầy | Một người gọi thay P-A nhưng chưa chứng minh quyền đại diện | Chưa đủ căn cứ; không được tiết lộ kết quả đặt lịch |

**I-A và I-B là hai ý định độc lập:** khác người bệnh, mỗi người muốn một lịch cho mình, nhưng cùng chọn S-A. Cần giữ được sự tồn tại của cả hai ý định dù chỉ một ý định được phân bổ.

**I-A-NHAC là liên hệ lại về cùng ý định:** đổi kênh không biến nó thành một nhu cầu mới. Có thể ghi thêm hoạt động hỗ trợ nếu chính sách yêu cầu, nhưng kết quả vẫn liên kết lịch hẹn gốc.

**I-KHAC là vấn đề quyền:** không được mặc định là gửi lặp hợp lệ, không được dùng thông tin của phiếu này để thay người đứng tên lịch. Việc một người biết nhãn tham chiếu hoặc số liên hệ không tự chứng minh họ có quyền xem hoặc sửa lịch.

Nếu thực tế người bệnh chưa có tham chiếu và không chắc là đặt thêm hay hỏi lại, BA cần quy định trạng thái chờ làm rõ. Không tự gộp hai ý định chỉ vì giống dịch vụ, cũng không tự tạo lịch thứ hai chỉ vì khác kênh.

### Worksheet W1: phân loại

| Phiếu | Ý định gốc | Độc lập / liên hệ lại / chờ xác minh quyền | Có được xét phân bổ mới? | Có được tiết lộ kết quả hiện có? | Lý do |
|---|---|---|---|---|---|
| I-A | … | … | … | … | … |
| I-B | … | … | … | … | … |
| I-A-NHAC | … | … | … | … | … |
| I-KHAC | … | … | … | … | … |

## 5. Thực hành ca chuẩn bằng worksheet

### 5.1. Thẻ quyết định do giảng viên cung cấp

> **Thẻ PB-1:** Trong bộ tình huống này, I-A được phân bổ S-A. I-B không được phân bổ S-A do đã đủ sức chứa. Không có ngoại lệ đặt vượt sức chứa. Lịch được xác nhận cho P-A có nhãn LH-A. P-B chưa đồng ý với bất kỳ suất thay thế nào.

Thẻ chỉ định kết quả nghiệp vụ để người học kiểm tra tính nhất quán, không phải chỉ dẫn tác động vào phần mềm. Người học không đóng vai hai kênh thao tác đồng thời, không cần mô phỏng truyền thông hay thứ tự xử lý kỹ thuật.

### 5.2. Cách làm trên giấy

1. Dùng W1 để chốt số ý định độc lập đủ quyền trong bộ đề.
2. Đọc thẻ PB-1, điền W2 bằng kết quả phân bổ đã được cho, không tự tăng sức chứa.
3. Viết thông báo riêng cho P-A và P-B theo phạm vi họ được biết; bổ sung cách trả lời I-A-NHAC và I-KHAC.
4. Điền W3 cho khoản giữ trước được thu theo ca chuẩn.
5. Đối chiếu W1, W2, W3 theo điều kiện nghiệm thu ở mục 8; ghi sai lệch còn mở nếu thiếu bằng chứng.

### Worksheet W2: kết quả phân bổ và liên kết

| Ý định | Người bệnh | Kết quả nghiệp vụ | Lịch hẹn xác nhận | Suất đã phân bổ | Có tạo lượt khám/chỉ định/kết quả? | Việc tiếp theo |
|---|---|---|---|---|---|---|
| I-A | P-A | … | … | … | … | … |
| I-B | P-B | … | … | … | … | … |
| I-A-NHAC | P-A | … | … | … | … | … |
| I-KHAC | Chưa đủ quyền đại diện | … | … | … | … | … |

Bổ sung dòng kiểm tra sức chứa: **S-A = … lịch hẹn xác nhận đang chiếm suất / sức chứa 1**. Chỉ đếm lịch hẹn duy nhất, không đếm số phiếu liên hệ hoặc số lần thông báo. S-B vẫn chưa có phân bổ trong ca chuẩn.

### 5.3. Sơ đồ kiểm tra kết quả nghiệp vụ

```mermaid
flowchart TD
    A["Hai ý định độc lập đã xác minh quyền"] --> B["Thẻ phân bổ PB-1"]
    B --> C["I-A có LH-A tại S-A"]
    B --> D["I-B chưa được phân bổ"]
    C --> E["Thông báo riêng cho P-A"]
    C --> F["Đối chiếu khoản giữ trước"]
    D --> G["Thông báo riêng cho P-B"]
    G --> H["Mời lựa chọn S-B nếu muốn"]
    H --> I["Chưa đồng ý thì chưa phân bổ S-B"]
    J["Liên hệ lại đúng I-A"] --> E
    K["Chưa chứng minh quyền đại diện"] --> L["Chờ xác minh - không tiết lộ lịch"]
```

Sơ đồ biểu diễn các kết luận và việc bàn giao nghiệp vụ. Nó không biểu diễn luồng giao tiếp giữa hệ thống hoặc cơ chế giải quyết tranh chấp kỹ thuật.

### 5.4. Thông báo mẫu tối thiểu

**Cho P-A, sau khi LH-A đã được xác nhận:**

“Lịch DV-HOC của bạn đã được xác nhận tại suất S-A, tham chiếu LH-A. Khoản giữ trước áp dụng trong bài là 100.000 VND. Bạn có thể dùng tham chiếu này khi cần hỏi lại hoặc yêu cầu thay đổi.”

**Cho P-B:**

“Suất S-A hiện không còn chỗ để xác nhận lịch cho bạn. Bạn chưa có lịch hẹn được xác nhận tại suất này. Bạn có muốn xem lựa chọn S-B không?”

Không ghi tên, hồ sơ, khoản thu hoặc lý do đến cơ sở của P-A trong thông báo cho P-B. Không nói P-B đã bị hủy lịch nếu P-B chưa từng có lịch xác nhận. Không ghi “đã chuyển sang S-B” khi P-B mới được giới thiệu lựa chọn.

**Cho I-A-NHAC sau khi xác minh đúng P-A:** trả kết quả LH-A hiện có và trạng thái khoản thu đã xác minh, không tạo lịch mới hoặc yêu cầu nộp lại khoản giữ trước.

**Cho I-KHAC:** giải thích cần xác minh quyền đại diện trước khi cung cấp thông tin; không xác nhận hoặc phủ nhận P-A có lịch với người chưa được phép nhận thông tin.

## 6. Đối chiếu tài chính: ba ca độc lập

**Không cộng dồn các ca A, B và C.** Mỗi ca có số dư đầu kỳ bằng 0 và bộ chứng từ riêng. Các dòng tiền dưới đây là dữ kiện giả lập đã được xác nhận của từng ca, không phải việc người học phải thực hiện.

### 6.1. Ca A: kết quả chuẩn, chỉ P-A nộp giữ trước

Dữ kiện bổ sung: sau khi LH-A được xác nhận, chứng từ THU-A ghi nhận đã thu 100.000 từ P-A. P-B chưa nộp tiền. Không ai đã được cung cấp dịch vụ.

### Worksheet W3: sổ khoản giữ trước

| Người bệnh / ý định | Lịch hẹn xác nhận | Thực thu | Đã hoàn | Tiền thu ròng | Nghĩa vụ còn giữ/hoàn | Doanh thu dịch vụ đã thực hiện | Khoản đòi bảo hiểm đã phát sinh |
|---|---|---:|---:|---:|---:|---:|---:|
| P-A / I-A | … | … | … | … | … | … | … |
| P-B / I-B | … | … | … | … | … | … | … |
| Tổng ca A | | … | … | … | … | … | … |

Điểm cần lý giải: 100.000 thực thu không biến thành 500.000 doanh thu, không tạo khoản phải thu bảo hiểm 300.000 và không làm phần người bệnh dự kiến chịu tăng từ 200.000 lên 300.000.

### 6.2. Ca B: phát hiện đã thu ở cả hai kênh

Bắt đầu lại từ dữ kiện lịch và thẻ PB-1. Dữ kiện tài chính riêng của ca B:

- THU-A: đã thu 100.000 của P-A, liên kết LH-A.
- THU-B: đã thu 100.000 của P-B nhưng I-B không có lịch xác nhận.
- HOAN-B: bằng chứng đã hoàn đủ 100.000 cho đúng người nộp của THU-B, đã được đối soát trong giả định ca này.
- Không có dịch vụ đã thực hiện, khoản khấu trừ hoặc khoản giữ lại khác.

Người học điền W3 riêng cho ca B và ghi một sai lệch: **thu khi chưa có lịch xác nhận**. Dù đã hoàn tiền, sai lệch vẫn cần lưu nguyên nhân, chứng từ gốc, chứng từ hoàn và người xác nhận xử lý. Không xóa THU-B khỏi sổ để giả vờ chưa từng thu.

Nếu chỉ có đề nghị hoàn mà chưa có bằng chứng đã hoàn, phải dùng trạng thái “chờ hoàn/chờ đối soát” phù hợp. Không ghi vào cột “đã hoàn”. Không tự coi khoản tiền này là được phép chuyển sang S-B; cần ý kiến hợp lệ của người nộp và chính sách được chấp nhận trước khi có thay đổi như vậy.

### 6.3. Ca C: người đang có lịch yêu cầu hủy

Bắt đầu lại từ ca A, nhưng coi đây là một ca độc lập:

- P-A có LH-A tại S-A và đã nộp 100.000 theo THU-C.
- Yêu cầu hủy của P-A đã được xác minh; người có thẩm quyền đã ghi nhận hủy LH-A chính thức theo QT-08.
- Không có dịch vụ đã thực hiện; toàn bộ 100.000 được hoàn theo QT-09.
- Ở mốc đánh giá thứ nhất, chỉ có phê duyệt hoàn, chưa có bằng chứng hoàn thành.
- Ở mốc đánh giá thứ hai, có chứng từ HOAN-C xác nhận đã hoàn đủ và đã đối soát.
- P-B chưa đồng ý đặt S-A hoặc S-B trong ca này.

Điền hai cột đánh giá trên giấy:

| Chỉ tiêu | Đã hủy chính thức, hoàn chưa hoàn thành | Hoàn đã hoàn thành và đối soát |
|---|---|---|
| LH-A còn chiếm S-A? | … | … |
| S-A có thể được xét phân bổ mới theo chính sách? | … | … |
| Thực thu lũy kế trong ca C | … | … |
| Đã hoàn lũy kế trong ca C | … | … |
| Tiền thu ròng | … | … |
| Khoản còn phải hoàn | … | … |
| Có tự xác nhận lịch cho P-B? | … | … |

Bài tách rõ việc giải phóng suất với việc hoàn tiền. Theo giả định đã chốt, S-A được giải phóng sau khi hủy được ghi nhận chính thức, không phải đợi chứng từ hoàn. Tuy nhiên, việc giải phóng suất không xóa nghĩa vụ hoàn tiền, và cũng không tự xác nhận một lịch mới cho P-B.

## 7. Quyền và dấu vết cần kiểm chứng

### 7.1. Ma trận quyền giả lập

| Vai trò | Được xem/được làm trong bài | Giới hạn cần thể hiện trên worksheet |
|---|---|---|
| P-A, P-B | Xem kết quả ý định, lịch và chứng từ của chính mình sau xác minh | Không xem người giữ suất còn lại hoặc tài chính của người khác |
| Nhân viên quầy đúng phạm vi | Xem tình trạng còn chỗ; hỗ trợ ý định của người được xác minh; đọc kết quả phân bổ được phép | Không tăng sức chứa, tự gộp hồ sơ, tự sửa quyết định phân bổ hoặc xem kết quả chuyên môn |
| Điều phối lịch có thẩm quyền | Xác nhận nghiệp vụ phân bổ/hủy trong phạm vi được giao, kèm căn cứ | Không tự đánh dấu hoàn tiền thành công, không lấy quyền xem lịch làm quyền truy cập mọi hồ sơ |
| Thu ngân | Xem liên kết người nộp, tham chiếu lịch/ý định và chứng từ cần cho thu/hoàn; lập hồ sơ hoàn theo quyền | Không cấp chỗ, không đánh dấu người bệnh đã sử dụng dịch vụ, không tự duyệt hoàn nếu chính sách yêu cầu duyệt riêng |
| Người phê duyệt hoàn | Duyệt theo chứng từ, lý do và phạm vi được giao | Phê duyệt chưa phải bằng chứng tiền đã về người nộp |
| Người đối soát được phân công | Đọc các tham chiếu cần thiết, xác nhận số liệu khớp và sai lệch còn mở | Không được xóa chứng từ hoặc xem nội dung chuyên môn không cần thiết |

Đây là phân quyền giả lập để người học kiểm tra yêu cầu, không phải mô hình bắt buộc cho mọi cơ sở. Quyền đại diện, phạm vi chi nhánh và quyền tài chính phải được xác nhận riêng trong dự án thật.

### 7.2. Nhật ký tối thiểu để giải thích được quyết định

Với mỗi quyết định, worksheet cần có: đối tượng liên quan, vai trò thực hiện, căn cứ quyền, kết quả, lý do, tham chiếu quyết định/chứng từ và người chịu trách nhiệm kiểm tra. Trong vận hành thực tế còn cần thông tin ghi nhận phù hợp để truy vết; bài giấy không yêu cầu mô phỏng thời điểm hoặc nội dung trao đổi kỹ thuật.

Ví dụ một dòng nghiệp vụ: “I-B; quầy đúng phạm vi; đã xác minh P-B; chưa được phân bổ S-A; căn cứ PB-1 và sức chứa 1; đã thông báo riêng; chưa thu tiền trong ca A.”

Nhật ký bảo mật và sổ tài chính không thay thế nhau. Tham chiếu AuditEvent giúp BA nhận diện nhu cầu lưu sự kiện truy cập và quyết định quyền; không có nghĩa mọi nhân viên được xem nhật ký thô. Worksheet phải hạn chế thông tin đến đúng người được phân công. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## 8. Điều kiện nghiệm thu bộ worksheet

Người học đối chiếu kết quả theo từng tiêu chí. Mỗi tiêu chí cần chỉ ra ô hoặc chứng từ hỗ trợ, không chỉ đánh dấu “đạt”.

| Tiêu chí | Bằng chứng cần có | Dấu hiệu không đạt |
|---|---|---|
| NC-01: Đếm đúng ý định | I-A, I-B là hai ý định độc lập; I-A-NHAC tham chiếu I-A | Bỏ mất I-B hoặc coi I-A-NHAC là nhu cầu mới |
| NC-02: Không vượt sức chứa | Theo PB-1, LH-A là lịch duy nhất đang chiếm S-A | Hai lịch xác nhận ở S-A hoặc đổi sức chứa để hợp thức hóa |
| NC-03: Xác nhận có căn cứ | LH-A khớp P-A, S-A và thẻ PB-1 | Chỉ có ảnh/bản hiển thị còn chỗ hoặc chỉ có chứng từ thu |
| NC-04: Kênh cho kết quả thống nhất | Cổng và quầy cùng tham chiếu một kết quả có thẩm quyền | Mỗi kênh giữ một kết luận thành công riêng cho S-A |
| NC-05: Liên hệ lại không nhân bản | I-A-NHAC trả LH-A, không thêm khoản thu | Lịch hoặc khoản giữ trước thứ hai cho cùng ý định |
| NC-06: Chưa đồng ý thì chưa đổi | P-B chỉ được mời chọn, S-B chưa có lịch | Tự chuyển P-B hoặc thu tiền cho lựa chọn chưa đồng ý |
| NC-07: Đúng quyền và riêng tư | I-KHAC chưa được nhận thông tin; P-B không biết dữ liệu P-A | Tiết lộ người giữ chỗ hoặc coi biết tham chiếu là đủ quyền |
| NC-08: Tài chính khớp từng ca | Thực thu trừ đã hoàn bằng tiền thu ròng; khoản giữ/hoàn khớp | Cộng các ca, ghi phê duyệt thành đã hoàn hoặc xóa khoản thu sai |
| NC-09: Chưa có dịch vụ | Lượt khám, chỉ định, kết quả không tự sinh trong giả định; doanh thu dịch vụ, khoản đòi bảo hiểm bằng 0 | Dùng lịch hẹn làm bằng chứng dịch vụ đã thực hiện |
| NC-10: Hủy và hoàn tách biệt | Ca C chỉ rõ lịch đã hủy, suất đã giải phóng, nghĩa vụ hoàn còn hay hết | Hủy bằng xóa dòng, hoặc cho rằng chỗ trống đồng nghĩa đã hoàn tiền |

Nếu phát hiện hai xác nhận mâu thuẫn trong tài liệu tình huống khác, ghi nhận ngoại lệ cho người có thẩm quyền xác minh nguồn quyết định và phương án hỗ trợ từng người bệnh. Không tự xóa một lịch, chuyển khoản thu của người này sang người khác hoặc yêu cầu người bệnh chứng minh quyền bằng dữ liệu nhạy cảm không cần thiết.

## 9. Sản phẩm mẫu: đối chiếu đầu-cuối

Bối cảnh của sản phẩm mẫu là cơ sở CS-HOC, nguồn lực NL-1, S-A sức chứa 1 và bốn phiếu ở mục 4. Đầu vào quyết định là PB-1, không phải lời hứa của từng kênh. Bộ hoàn chỉnh dưới đây nối việc phân loại, phân bổ, thông báo, quyền và đối soát; ba ca tiền vẫn độc lập. Người học chỉ đọc và đối chiếu các trạng thái đã cho trên giấy.

<details>
<summary>Mở sau khi hoàn thành W1, W2 và ba ca tài chính</summary>

### 9.1. W1 và W2 đã điền

| Phiếu | Kết quả đúng |
|---|---|
| I-A | Một ý định độc lập đủ quyền; theo PB-1 được xác nhận LH-A tại S-A |
| I-B | Một ý định độc lập đủ quyền; chưa được phân bổ S-A; có thể nhận lời mời chọn suất khác |
| I-A-NHAC | Cùng ý định I-A; sau xác minh trả lại LH-A; không tạo lịch, khoản thu mới |
| I-KHAC | Chờ xác minh quyền đại diện; không tiết lộ có hay không lịch của P-A; không được sửa/hủy |

Có **hai ý định độc lập đủ quyền**, **một lịch xác nhận chiếm S-A**, không có lịch xác nhận tại S-B. I-KHAC chưa được tính là ý định mới đủ quyền. Không có lượt khám, chỉ định hoặc kết quả mới trong phạm vi bài.

**W1 hoàn chỉnh:**

| Phiếu | Ý định gốc | Phân loại | Xét phân bổ mới? | Tiết lộ kết quả hiện có? | Căn cứ |
|---|---|---|---|---|---|
| I-A | I-A | Độc lập | Có, trong lần xét của PB-1 | Chỉ cho P-A đúng quyền | Đã xác minh người đặt cho mình |
| I-B | I-B | Độc lập | Có, nhưng không được phân bổ S-A theo PB-1 | Chỉ kết quả của I-B cho P-B | Ý định hợp lệ vẫn có thể hết chỗ |
| I-A-NHAC | I-A | Liên hệ lại | Không | LH-A cho P-A sau xác minh | Không có nhu cầu mới |
| I-KHAC | Chưa xác minh liên hệ đại diện cho I-A | Chờ xác minh quyền | Không | Không xác nhận hoặc phủ nhận lịch của P-A | Biết tham chiếu chưa chứng minh quyền |

**W2 hoàn chỉnh:**

| Ý định hoặc liên hệ | Người bệnh | Kết quả | Lịch xác nhận | Suất phân bổ | Lượt khám / chỉ định / kết quả mới | Việc tiếp theo |
|---|---|---|---|---|---|---|
| I-A | P-A | Đã xác nhận theo PB-1 | LH-A | S-A | Không / không / không | Thông báo P-A; đối chiếu THU-A ở ca A |
| I-B | P-B | Chưa được phân bổ S-A | Không | Không | Không / không / không | Thông báo P-B; mời chọn S-B, chờ đồng ý |
| I-A-NHAC | P-A | Trả kết quả gốc | Tham chiếu LH-A, không tạo mới | Tham chiếu S-A, không chiếm thêm | Không / không / không | Trả lời riêng sau xác minh; không thu lại |
| I-KHAC | Chưa đủ quyền đại diện | Chờ xác minh quyền | Không tiết lộ | Không tiết lộ | Không / không / không | Người phụ trách xác minh quyền xử lý |

Dòng sức chứa: **S-A = 1 lịch xác nhận duy nhất / sức chứa 1; S-B = 0 / 1**. Hai thông báo đầu ra là nguyên văn mẫu cho P-A và P-B ở mục 5.4; mỗi bản chỉ trao cho đúng người đã xác minh. Quyền dùng ma trận mục 7.1. Dòng dấu vết mẫu ở mục 7.2 liên kết I-B với PB-1, lý do hết sức chứa và vai trò được phép, không chứa thông tin cá nhân của P-A.

### 9.2. Ca A

| Đối tượng | Thực thu | Đã hoàn | Tiền thu ròng | Nghĩa vụ còn giữ/hoàn | Doanh thu dịch vụ | Khoản đòi bảo hiểm |
|---|---:|---:|---:|---:|---:|---:|
| P-A / LH-A | 100.000 | 0 | 100.000 | 100.000 giữ trước | 0 | 0 |
| P-B / chưa có lịch | 0 | 0 | 0 | 0 | 0 | 0 |
| Tổng ca A | 100.000 | 0 | 100.000 | 100.000 | 0 | 0 |

### 9.3. Ca B

| Đối tượng | Thực thu | Đã hoàn | Tiền thu ròng | Nghĩa vụ còn giữ/hoàn | Doanh thu dịch vụ | Khoản đòi bảo hiểm |
|---|---:|---:|---:|---:|---:|---:|
| P-A / LH-A | 100.000 | 0 | 100.000 | 100.000 giữ trước | 0 | 0 |
| P-B / I-B | 100.000 | 100.000 | 0 | 0 | 0 | 0 |
| Tổng ca B | 200.000 | 100.000 | 100.000 | 100.000 | 0 | 0 |

THU-B và HOAN-B vẫn tồn tại với liên kết và lý do. Trước khi có bằng chứng hoàn thành HOAN-B, tổng thực thu vẫn là 200.000, đã hoàn là 0, tiền thu ròng là 200.000, gồm 100.000 giữ trước cho P-A và 100.000 còn phải hoàn cho người nộp của P-B. Không tính tiền đang chờ hoàn vào khoản giữ trước hợp lệ của LH-A.

### 9.4. Ca C

| Chỉ tiêu | Hoàn chưa hoàn thành | Hoàn đã hoàn thành và đối soát |
|---|---:|---:|
| Lịch xác nhận còn chiếm S-A | 0 | 0 |
| Thực thu lũy kế | 100.000 | 100.000 |
| Đã hoàn lũy kế | 0 | 100.000 |
| Tiền thu ròng | 100.000 | 0 |
| Khoản còn phải hoàn | 100.000 | 0 |
| Doanh thu dịch vụ / khoản đòi bảo hiểm | 0 / 0 | 0 / 0 |

S-A được xét phân bổ mới theo chính sách từ khi hủy chính thức, nhưng chưa có lịch cho P-B vì chưa có sự đồng ý và xác nhận mới. Lịch LH-A vẫn giữ lịch sử hủy, không bị xóa khỏi hồ sơ đối chiếu.

### 9.5. Vì sao chọn thiết kế này và cách nghiệm thu

1. **Tách ý định khỏi liên hệ lại:** W1 cho phép tiếp tục phục vụ ở kênh khác nhưng vẫn chỉ có một LH-A và một khoản giữ trước. Nếu quan hệ chưa rõ thì để chờ làm rõ, không gộp bằng tên hoặc số liên hệ.
2. **Một căn cứ phân bổ cho cả hai kênh:** W2 tham chiếu PB-1 và QT-01 nên không có hai cam kết cho S-A. Trường hợp thiếu thẻ phải giữ kết quả chờ, không để thu ngân hay nhân viên tự chọn người nhận suất.
3. **Tách lịch khỏi tiền và dịch vụ:** W3 giữ được lịch đã hủy cùng nghĩa vụ hoàn còn mở. Thu tiền không tạo lượt khám, doanh thu hoặc khoản đòi bảo hiểm; hoàn tiền thành công cũng không xóa sai lệch thu thiếu lịch.
4. **Đúng quyền trên từng đầu ra:** Thông báo P-B chỉ giải thích trạng thái của P-B. Người chưa chứng minh quyền đại diện không được dùng LH-A để nhận thông tin hoặc yêu cầu thay đổi.

| Điều kiện đã cho | Khi đối chiếu worksheet | Kết quả chấp nhận |
|---|---|---|
| PB-1 hợp lệ và S-A sức chứa 1 | Kiểm tra W2 và thông báo từng kênh | Chỉ LH-A chiếm S-A; P-B chưa có lịch; không lộ dữ liệu P-A |
| I-A-NHAC đã xác minh cùng ý định I-A | Kiểm tra số lịch và số khoản thu | Trả LH-A; không thêm lịch hoặc khoản thu |
| Ca B có THU-B và HOAN-B đã đối soát | Đối chiếu W3 với chứng từ | Giữ cả hai chứng từ; tổng thu ròng 100.000, không đòi bảo hiểm |
| Ca C đã hủy chính thức nhưng mới duyệt hoàn | Đối chiếu lịch và nghĩa vụ tiền | S-A được giải phóng theo QT-08; còn phải hoàn 100.000; chưa có lịch mới cho P-B |
| I-KHAC chưa chứng minh quyền | Kiểm tra nội dung trả lời | Chỉ yêu cầu hoàn tất xác minh quyền, không tiết lộ có hay không lịch |

**Nhánh ngoại lệ đã xử lý:** Ca B ghi sai lệch “thu khi chưa có lịch xác nhận”, thu ngân liên kết THU-B với I-B và HOAN-B; người đối soát xác nhận đúng người nộp, đúng số tiền rồi mới đóng nghĩa vụ hoàn. Nếu mới có duyệt hoàn thì ghi còn phải hoàn 100.000, không ghi đã hoàn. Hồ sơ sai lệch chỉ được đánh dấu xử lý xong khi có căn cứ và người phụ trách xác nhận, không bị xóa dù số dư đã về 0.

</details>

## Lỗi thường gặp và cách sửa

| Lỗi phân tích | Hậu quả | Cách sửa ở mức nghiệp vụ |
|---|---|---|
| “Cả hai kênh thấy trống nên cả hai đều thành công” | Hai cam kết cho một suất | Chốt nguồn quyết định phân bổ, điều kiện xác nhận và sức chứa dùng chung |
| “Mỗi lần liên hệ là một lịch” | Nhân bản lịch và khoản thu | Phân biệt ý định với liên hệ hỗ trợ, yêu cầu tham chiếu và xác minh quan hệ |
| “Trùng tên hoặc chung số liên hệ thì gộp” | Sai người bệnh, lộ thông tin | Có quy trình xác minh riêng; không gộp hồ sơ trong bài đặt lịch |
| “Đã thu thì được giữ chỗ” | Dùng tài chính hợp thức hóa phân bổ sai | Đối soát chứng từ, xử lý khoản thu thiếu lịch; không tự ưu tiên bằng tiền |
| “Không được S-A thì tự chuyển S-B” | Lịch thay thế không phản ánh mong muốn người bệnh | Tách lời mời, sự đồng ý và xác nhận phân bổ |
| “Phê duyệt hoàn là đã hoàn” | Sổ thu ròng sai, người nộp vẫn thiếu tiền | Theo dõi riêng đề nghị, duyệt, bằng chứng hoàn và kết quả đối soát |
| “Hủy lịch thì xóa hết chứng từ” | Mất căn cứ giải quyết khiếu nại | Giữ liên kết lịch sử, lý do, chứng từ thu và hoàn |
| “Gói dự kiến 500.000 tức là đã có doanh thu” | Ghi nhận sai dịch vụ và quyền lợi bảo hiểm | Tách dự kiến, khoản giữ trước và sự kiện cung cấp dịch vụ |

## Bài thực hành

Bốn bài dưới đây là các ca độc lập, làm hoàn toàn bằng worksheet trên giấy, từ phân loại cơ bản đến tổng hợp quyền, lịch và tiền. Không thực hiện giao dịch, không mở ứng dụng và không mô phỏng thao tác kỹ thuật. Dùng các chính sách giả lập QT-01 đến QT-10; không cộng tiền giữa các bài.

### Bài tập 1: hai kênh nhưng chỉ một ý định

Một P-C giả lập đã xác minh hỏi ở cổng và quầy về **cùng một nhu cầu**. Hai phiếu đã được xác minh liên kết cùng ý định I-C. Thẻ PB-C cho biết I-C được phân bổ S-A, lịch LH-C. Chứng từ duy nhất ghi đã thu 100.000, chưa hoàn, chưa cung cấp dịch vụ.

Nộp: số ý định, số lịch chiếm suất, số khoản thu, thông báo cho cả hai kênh và số tiền thu ròng. Giải thích vì sao không thể kết luận có hai người tranh chỗ chỉ từ số kênh.

### Bài tập 2: chưa biết tiền đã về người nộp chưa

Ca riêng có hai ý định độc lập I-D và I-E. Thẻ phân bổ cho I-D một lịch ở S-A. Cả hai người đã nộp 100.000 mỗi người. Với I-E chỉ có phê duyệt hoàn 100.000, chưa có bằng chứng hoàn thành. Không có dịch vụ đã thực hiện.

Nộp: sổ giữ trước và phải hoàn, tiền thu ròng, người chịu trách nhiệm bổ sung bằng chứng. Soạn một câu thông báo về trạng thái hoàn mà không hứa là tiền đã về.

### Bài tập 3: chưa có quyết định phân bổ

Hai ý định I-F, I-G đều hợp lệ, cùng chọn S-A. Cả hai kênh chỉ có bảng hiển thị còn chỗ; không có thẻ quyết định, không có lịch xác nhận, không có chứng từ thu. Một nhân viên đề xuất ghi cả hai là thành công rồi xử lý sau.

Nộp: kết luận nào được phép đưa ra, đầu ra nào phải để chờ, căn cứ cần xin từ chủ nghiệp vụ và thông báo không tiết lộ người còn lại. Không tự chọn I-F hoặc I-G.

### Bài tập 4: tổng hợp hủy lịch, quyền và nghĩa vụ hoàn

Ca riêng có P-H đã xác minh, lịch LH-H chiếm S-X sức chứa 1 và chứng từ THU-H đã thu 100.000. Yêu cầu hủy của chính P-H hợp lệ; điều phối đúng thẩm quyền đã ghi nhận hủy chính thức. Khoản hoàn 100.000 mới được duyệt, chưa có bằng chứng hoàn thành; không có dịch vụ đã thực hiện. I-J của P-J là ý định độc lập hợp lệ muốn S-X, nhưng chưa có quyết định phân bổ mới hoặc lịch cho P-J. Một người khác biết tham chiếu LH-H yêu cầu bản sao chứng từ THU-H và hỏi số tiền đã hoàn, nhưng chưa chứng minh quyền đại diện.

Nộp: (a) bảng trạng thái LH-H, sức chứa đang chiếm ở S-X, kết quả I-J và nghĩa vụ thu/hoàn; (b) ba thông báo riêng cho P-H, P-J và người chưa đủ quyền; (c) hai dòng dấu vết cho hủy và duyệt hoàn, gồm đối tượng, vai trò, căn cứ, kết quả và liên kết chứng từ; (d) người phụ trách và bằng chứng cần có để đóng nghĩa vụ hoàn. Không tự phân bổ S-X cho I-J hoặc đánh dấu hoàn thành hoàn.

<details>
<summary>Đáp án gợi ý bốn bài thực hành</summary>

- **Bài 1:** Một ý định I-C, một lịch LH-C chiếm S-A, một khoản thu 100.000; tiền thu ròng và nghĩa vụ giữ trước đều 100.000. Hai kênh trả cùng LH-C sau xác minh đúng người. Số kênh không quyết định số ý định.
- **Bài 2:** Thực thu 200.000, đã hoàn được xác nhận 0, tiền thu ròng 200.000. Trong đó 100.000 giữ trước gắn lịch của I-D và 100.000 còn phải hoàn cho người nộp của I-E. Thu ngân theo dõi hồ sơ hoàn theo quyền; người đối soát xác minh bằng chứng hoàn thành. Có thể nói: “Khoản hoàn 100.000 đã được phê duyệt, hiện chưa có xác nhận hoàn thành để kết luận tiền đã về người nộp.”
- **Bài 3:** Có hai ý định hợp lệ nhưng chưa đủ căn cứ xác nhận ai có suất. Cần quyết định từ nguồn phân bổ có thẩm quyền theo chính sách đã chốt. Không ghi hai thành công, không thu tiền theo ca chuẩn, không tự đổi sức chứa. Có thể thông báo riêng: “Chúng tôi đã ghi nhận mong muốn đặt S-A của bạn, hiện chưa có lịch hẹn được xác nhận.”
- **Bài 4:** LH-H đã hủy nhưng giữ lịch sử; S-X có 0 lịch đang chiếm / sức chứa 1, được xét phân bổ mới theo QT-08. I-J chưa có lịch vì còn thiếu quyết định phân bổ, không tự trở thành người giữ suất. Thực thu 100.000, đã hoàn có bằng chứng 0, thu ròng 100.000; khoản giữ trước cho lịch đang hoạt động 0, còn phải hoàn 100.000; doanh thu và khoản đòi bảo hiểm đều 0. Thông báo P-H: “LH-H đã được hủy; khoản hoàn 100.000 đã được duyệt, hiện chưa có xác nhận hoàn thành.” Thông báo P-J: “Mong muốn đặt S-X của bạn đã được ghi nhận, hiện chưa có lịch xác nhận.” Với người chưa đủ quyền: “Cần xác minh quyền đại diện trước khi cung cấp thông tin lịch hoặc chứng từ”; không cho biết khoản đã thu/hoàn. Dòng hủy ghi LH-H, điều phối đúng quyền, yêu cầu hợp lệ của P-H và QT-08, kết quả hủy, liên kết THU-H. Dòng hoàn ghi nghĩa vụ từ THU-H, người phê duyệt hoàn đúng phạm vi, QT-09 và quyết định duyệt, kết quả “đã duyệt, chưa hoàn thành”; không bịa tham chiếu chứng từ hoàn chưa có. Thu ngân theo dõi hồ sơ hoàn, người đối soát được phân công cần bằng chứng hoàn đúng người nộp, đủ 100.000 và liên kết THU-H trước khi xác nhận nghĩa vụ bằng 0. Tách các trạng thái này giúp không tuyên bố tiền đã về chỉ vì suất đã trống.

</details>

## Câu hỏi tự kiểm tra

1. P-B không có lịch tại S-A có đồng nghĩa hồ sơ P-B không hợp lệ không?
2. Tại sao cần kiểm tra quyền ngay cả khi người hỏi đọc đúng tham chiếu LH-A?
3. Khoản giữ trước 100.000 có làm tổng phân bổ giá dịch vụ thành 600.000 không?
4. Sau khi hủy chính thức và trước khi hoàn xong, S-A có thể trống trong khi cơ sở vẫn còn nghĩa vụ tiền không?
5. Nếu một báo cáo nói có bốn lần liên hệ thì đã đủ kết luận có bốn lịch hẹn chưa?

<details>
<summary>Đáp án gợi ý năm câu hỏi tự kiểm tra</summary>

- **Câu 1:** Không. Hợp lệ về hồ sơ và điều kiện đặt khác với được phân bổ một nguồn lực hữu hạn.
- **Câu 2:** Biết tham chiếu không chứng minh quyền xem hoặc đại diện; cần xác minh đúng người và phạm vi được phép.
- **Câu 3:** Không. Đây là khoản thu trước trong phần dự kiến người bệnh chịu, không phải phụ thu ngoài 500.000.
- **Câu 4:** Có, theo chính sách giả lập đã chốt. Trạng thái suất và trạng thái hoàn tiền phải đối chiếu nhưng không bị nhập làm một.
- **Câu 5:** Chưa. Cần phân loại ý định, liên hệ lại và lịch hẹn duy nhất.

</details>

## Checklist nghiệm thu

- [ ] Chỉ dùng dữ liệu giả lập và worksheet, không thử trên dịch vụ hoặc hồ sơ thật.
- [ ] Đã phân biệt hồ sơ người bệnh, ý định, lịch hẹn, lượt khám, chỉ định và kết quả.
- [ ] I-A, I-B được giữ riêng; I-A-NHAC không tạo bản sao; I-KHAC chưa được tiết lộ thông tin.
- [ ] Có căn cứ cho đúng một lịch chiếm S-A; chưa có căn cứ thì không tuyên bố thành công.
- [ ] Thông báo mỗi kênh chỉ nói về người nhận và trạng thái của họ.
- [ ] Lựa chọn thay thế cần người bệnh đồng ý, không tự chuyển.
- [ ] Mỗi ca tài chính có bảng riêng; tổng thu, hoàn và tiền thu ròng khớp.
- [ ] Không cộng khoản giữ trước thêm lần nữa vào giá; chưa phát sinh yêu cầu thanh toán bảo hiểm.
- [ ] Hủy, giải phóng suất, phê duyệt hoàn và hoàn thành hoàn được phân biệt.
- [ ] Mọi sai lệch còn mở có người phụ trách, bằng chứng cần bổ sung và điều kiện đóng.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để đối chiếu khái niệm, không cung cấp thay chính sách phân bổ, tài chính hay quyền đại diện của bộ đề:

1. [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html). Phạm vi cuộc hẹn dự kiến; việc nhìn thấy thời gian có vẻ sẵn có không tự bảo đảm đặt được.
2. [HL7 FHIR R4: Slot](https://hl7.org/fhir/R4/slot.html). Khái niệm khoảng lịch và sự phụ thuộc của sức chứa vào quy tắc dịch vụ.
3. [HL7 FHIR R4: Encounter](https://hl7.org/fhir/R4/encounter.html). Phân biệt cuộc hẹn với đối tượng ghi nhận lượt tương tác cung cấp dịch vụ, kể cả trường hợp lượt dự kiến.
4. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Nhu cầu ghi sự kiện có thể kiểm tra và kiểm soát việc tiếp cận nhật ký.

Các nhãn trạng thái tiếng Việt trên worksheet là ngôn ngữ nghiệp vụ của bài, chưa phải ánh xạ kỹ thuật sang FHIR. Mọi mức giá, phân bổ người bệnh/bảo hiểm, khoản giữ trước và điều kiện hoàn đều là giả định học tập; không suy rộng thành tư vấn pháp lý, tài chính hoặc bảo hiểm. Bài dừng ở phân tích đặt lịch và đối soát, không hướng dẫn chẩn đoán hay điều trị.
