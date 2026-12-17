# Ước lượng TAM, SAM, SOM và kiểm tra giả định đầu vào

> **Trọng tâm bài học:** Xây ước lượng TAM, SAM và SOM có thể dựng lại từ đơn vị mua, ranh giới thị trường, kỳ đo và giả định đầu vào. **Nguyên tắc cốt lõi:** Không chọn một tỷ lệ thị phần tùy ý để làm SOM; hãy nối kết quả với phễu bán, khả năng triển khai, duy trì khách hàng và bằng chứng có thể làm thay đổi quyết định.

## Mục tiêu học tập

- Phân biệt TAM, SAM, SOM bằng cùng một đơn vị, phạm vi và mốc thời gian.
- Lập ước lượng từ dưới lên, dùng ước lượng từ trên xuống để tìm điểm bất hợp lý.
- Xây SOM từ phễu tiếp cận, chuyển đổi, năng lực triển khai và duy trì khách hàng.
- Ghi lại giả định, chất lượng bằng chứng và phép kiểm chứng cần thực hiện.
- Dùng phân tích độ nhạy để chọn việc cần học tiếp trước khi chốt định vị, ưu tiên tính năng hoặc lộ trình ra mắt.

Một sản phẩm có thể giải quyết một vấn đề có thật nhưng vẫn khó phát triển thành hoạt động kinh doanh bền vững. Nhóm người gặp vấn đề có thể quá nhỏ, mức sẵn sàng chi trả thấp, hoặc chi phí tiếp cận vượt quá khả năng của đội ngũ. Ngược lại, một con số thị trường rất lớn cũng không cho biết sản phẩm có thể giành được bao nhiêu khách hàng trong năm tới.

Trong quản lý sản phẩm, ước lượng thị trường giúp nối ba câu hỏi: **vấn đề đáng giải quyết đến mức nào, nên phục vụ ai trước và có thể đạt kết quả gì với nguồn lực thực tế**. TAM, SAM và SOM là ba lớp của lập luận đó. Giá trị của chúng nằm ở các ranh giới, phép tính và giả định có thể kiểm tra, không nằm ở việc tạo ra con số hấp dẫn nhất.

**Quy ước cho bài học:** toàn bộ số liệu của sản phẩm, thị trường và bài tập dưới đây là dữ liệu giả định để luyện phương pháp. Chúng không phải kết quả khảo sát hay số liệu thị trường Việt Nam. Tiền tệ là VND; “triệu đồng”, “tỷ đồng” và “nghìn tỷ đồng” được ghi rõ để tránh nhầm đơn vị.

## 1. Hiểu ba lớp thị trường trước khi tính

### TAM: toàn bộ nhu cầu trong phạm vi sản phẩm đã định nghĩa

**TAM, Total Addressable Market**, là tổng cơ hội nhu cầu nếu có thể phục vụ toàn bộ khách hàng thuộc thị trường được định nghĩa, chưa giới hạn bởi khả năng tiếp cận hiện tại của một doanh nghiệp. Có thể biểu diễn bằng số tài khoản mua tiềm năng hoặc giá trị doanh thu tiềm năng trong một kỳ.

TAM vẫn có ranh giới. Nếu đang làm phần mềm quản lý lịch hẹn cho cơ sở dịch vụ nhỏ tại Việt Nam, TAM không mặc nhiên là toàn bộ ngành phần mềm thế giới hoặc tổng doanh thu ngành dịch vụ. Cần nói rõ loại khách hàng, vấn đề, địa lý và mô hình thu tiền mà con số mô tả.

### SAM: phần nhu cầu mà giải pháp có thể phục vụ trong phạm vi lựa chọn

**SAM, Serviceable Available Market**, là phần của TAM phù hợp với phạm vi cung cấp giải pháp: phân khúc, ngôn ngữ, địa lý, chức năng thiết yếu, tích hợp, điều kiện vận hành và yêu cầu tuân thủ liên quan.

Ví dụ, phiên bản đầu chỉ dành cho cơ sở một địa điểm, dùng tiếng Việt và không cần tích hợp với hệ thống quản trị chuỗi. Các cơ sở nhiều địa điểm có nhu cầu nhưng đòi hỏi tích hợp chưa có sẽ không thuộc SAM của phiên bản này.

SAM có thể thay đổi khi sản phẩm hoặc chiến lược thay đổi. Một tính năng mở rộng tích hợp có thể làm tăng SAM, nhưng không chứng minh rằng đội ngũ sẽ bán được ngay cho toàn bộ phần tăng thêm.

### SOM: phần có thể giành được trong một khoảng thời gian cụ thể

**SOM, Serviceable Obtainable Market**, là phần SAM mà doanh nghiệp có khả năng giành được trong một khoảng thời gian, xét cạnh tranh, sức hút của đề xuất giá trị, kênh phân phối, nguồn lực, năng lực phục vụ và duy trì khách hàng.

“SOM trong 12 tháng đầu” phải dựa trên cách khách hàng thực sự đi từ được tiếp cận đến mua và tiếp tục sử dụng. Phát biểu “chỉ cần lấy 1% thị trường” chưa phải mô hình SOM nếu không giải thích được 1% đó đến từ đâu.

| Lớp | Câu hỏi chính | Ví dụ đơn vị | Không nên bị hiểu thành |
|---|---|---|---|
| TAM | Toàn bộ cơ hội trong thị trường đã định nghĩa lớn đến đâu? | Tài khoản mua; tỷ đồng/năm | Tất cả doanh thu của một ngành rộng hơn |
| SAM | Giải pháp và phạm vi cung cấp đã chọn phục vụ được phần nào? | Tài khoản mua; tỷ đồng/năm | Chỉ những người đang nằm trong danh sách bán hàng |
| SOM | Có thể giành và giữ được phần nào trong kỳ kế hoạch? | Khách hàng cuối kỳ; doanh thu cuối kỳ quy đổi năm | Một tỷ lệ tùy chọn nhân vào SAM |

Nếu cùng ranh giới, đơn vị và cách đo, cần có quan hệ `SOM ≤ SAM ≤ TAM`. Nếu phép tính vi phạm quan hệ này, hãy kiểm tra định nghĩa trước khi sửa công thức. Không so một SOM doanh thu tích lũy ba năm với một SAM doanh thu một năm rồi kết luận thị trường có vấn đề.

Sơ đồ dưới đây thể hiện cả luồng tính và vòng quay kiểm chứng. Nhánh thiếu bằng chứng quay về định nghĩa hoặc đầu vào, thay vì cố làm cho con số lớn hơn.

```mermaid
flowchart TD
    A["Chốt vấn đề, đơn vị mua và kỳ đo"] --> B["Đếm tài khoản TAM và xác định ARPA"]
    B --> C["Lọc có điều kiện để xác định SAM"]
    C --> D["Dựng phễu theo kênh và loại trùng"]
    D --> E["Kiểm tra lịch triển khai và duy trì"]
    E --> F["Tính SOM cuối kỳ và ARR"]
    F --> G{"Giả định đủ bằng chứng cho quyết định?"}
    G -->|Chưa đủ| H["Chọn phép kiểm và đo lại đầu vào"]
    H --> B
    G -->|Đủ cho bước hiện tại| I["Chốt ưu tiên và mốc rà soát mô hình"]
```

## 2. Chốt ranh giới và đơn vị đếm

Trước khi tìm số liệu, viết một câu định nghĩa thị trường và một bảng quy ước. Đây là cách ngăn việc thay đổi mẫu số âm thầm trong quá trình tính.

### Tình huống xuyên suốt: phần mềm Hẹn Gọn

Hẹn Gọn là sản phẩm giả định giúp cơ sở dịch vụ nhỏ quản lý lịch hẹn và nhắc khách đến hẹn. Đơn vị mua là doanh nghiệp; người sử dụng hằng ngày có thể là chủ cơ sở, lễ tân và nhân viên. Sản phẩm thu phí theo doanh nghiệp, không thu riêng theo từng người dùng.

**Câu định nghĩa:** ước lượng cơ hội doanh thu thuê bao hằng năm của phần mềm quản lý lịch hẹn cho các doanh nghiệp dịch vụ nhỏ có quy trình đặt hẹn tại Việt Nam, trong đó SAM của phiên bản đầu chỉ gồm doanh nghiệp một địa điểm đáp ứng các điều kiện vận hành đã chọn.

| Thành phần | Quy ước của tình huống |
|---|---|
| Vấn đề | Quản lý lịch hẹn rời rạc và khó nhắc khách đến hẹn |
| Đơn vị khách hàng | Một doanh nghiệp có quyền quyết định mua một thuê bao |
| Người trả tiền | Chủ doanh nghiệp hoặc người được giao ngân sách |
| Địa lý TAM | Việt Nam trong ví dụ giả định |
| Phân khúc SAM | Doanh nghiệp một địa điểm, có đủ lượng lịch hẹn, phù hợp quy trình phiên bản đầu |
| Giá trị mỗi tài khoản | 6 triệu đồng/năm, giả định sau chiết khấu, chưa gồm thuế và dịch vụ triển khai |
| Mốc quy mô thị trường | Ảnh chụp giả định tại đầu kỳ kế hoạch |
| Kỳ SOM | 12 tháng kể từ khi bắt đầu bán; báo cáo khách hàng đang trả phí ở cuối tháng 12 |
| Cách báo cáo doanh thu SOM | Giá trị thuê bao cuối kỳ quy đổi theo năm, không phải doanh thu thực nhận trong 12 tháng |

### Bốn lỗi đơn vị thường gặp

**Nhầm người dùng với tài khoản mua.** Một cơ sở có 8 nhân viên sử dụng phần mềm nhưng chỉ mua 1 thuê bao. Lấy số nhân viên nhân với giá thuê bao theo cơ sở sẽ phóng đại thị trường.

**Nhầm doanh nghiệp với địa điểm.** Một doanh nghiệp có 5 địa điểm có thể mua một hợp đồng chung hoặc năm gói riêng. Phải chọn một quy tắc và dùng nhất quán. Không cộng số doanh nghiệp vào số địa điểm.

**Nhầm giao dịch với doanh thu của sản phẩm.** Nếu sản phẩm kết nối các dịch vụ và thu phí theo tỷ lệ giao dịch, tổng giá trị giao dịch không phải doanh thu. Cần tách giá trị giao dịch, tỷ lệ thu phí thực tế và các khoản hoàn, hủy có liên quan. Không áp công thức thuê bao cho mô hình thu phí giao dịch mà không đổi đơn vị.

**Nhầm giá niêm yết với doanh thu bình quân.** Gói công khai có thể là 8 triệu đồng/năm nhưng doanh thu bình quân sau chiết khấu và cơ cấu gói chỉ là 6 triệu đồng/năm. Trong bài này, dùng 6 triệu đồng/năm cho nhất quán. Đây vẫn là giả định phải kiểm tra, không phải bằng chứng người mua chắc chắn trả mức đó.

## 3. Ước lượng TAM và SAM từ dưới lên

### 3.1. Công thức cơ bản

Với một mô hình thuê bao đơn giản:

```text
TAM theo năm = Số tài khoản mua tiềm năng × Doanh thu bình quân mỗi tài khoản mỗi năm

SAM theo năm = Số tài khoản phù hợp phạm vi phục vụ × Doanh thu bình quân tương ứng mỗi năm
```

Doanh thu bình quân mỗi tài khoản thường được gọi là ARPA, Average Revenue per Account. Khi có nhiều phân khúc với mức giá khác nhau, nên tính từng phân khúc rồi cộng:

```text
TAM = Σ (Số tài khoản của phân khúc i × ARPA năm của phân khúc i)
```

Các phân khúc phải không trùng nhau. Không lấy nhóm “cơ sở làm đẹp” cộng với nhóm “cơ sở ở thành phố lớn” nếu một cơ sở có thể thuộc cả hai nhóm.

### 3.2. Tính TAM của Hẹn Gọn

Giả định có 200.000 doanh nghiệp thuộc định nghĩa thị trường và ARPA tiềm năng là 6 triệu đồng/năm:

```text
TAM = 200.000 doanh nghiệp × 6.000.000 đồng/doanh nghiệp/năm
    = 1.200.000.000.000 đồng/năm
    = 1.200 tỷ đồng/năm
    = 1,2 nghìn tỷ đồng/năm
```

TAM này là tiềm năng ở mức giá giả định nếu mọi tài khoản đủ điều kiện đều mua một giải pháp thuộc phạm vi đã định nghĩa. Nó không phải dự báo doanh thu cho Hẹn Gọn, cũng không phải bằng chứng toàn bộ số tiền đang được chi trên thị trường hiện tại.

### 3.3. Tách SAM bằng các bộ lọc có điều kiện

Giả định quy mô được lọc tuần tự như sau:

| Bước | Điều kiện | Tỷ lệ trên nhóm ngay trước | Số doanh nghiệp còn lại |
|---|---|---:|---:|
| 0 | Thuộc TAM đã định nghĩa | 100% | 200.000 |
| 1 | Chỉ có một địa điểm | 50% | 100.000 |
| 2 | Có lượng lịch hẹn phù hợp ngưỡng của sản phẩm, trong nhóm một địa điểm | 50% | 50.000 |
| 3 | Quy trình phù hợp phiên bản đầu, trong nhóm đã qua hai bộ lọc | 80% | 40.000 |

```text
Số tài khoản SAM = 200.000 × 50% × 50% × 80% = 40.000
SAM = 40.000 × 6.000.000 = 240.000.000.000 đồng/năm
    = 240 tỷ đồng/năm
```

Điểm quan trọng là **mẫu số của từng tỷ lệ**. Tỷ lệ 80% ở bước 3 là tỷ lệ phù hợp trong 50.000 doanh nghiệp đã qua hai bước trước, không phải tỷ lệ trên toàn bộ 200.000 doanh nghiệp.

Không cần giả định các bộ lọc độc lập khi đã có đúng tỷ lệ có điều kiện. Ngược lại, nếu ba tỷ lệ đều lấy từ ba khảo sát riêng trên toàn thị trường, nhân chúng với nhau có thể sai vì các thuộc tính có tương quan. Cần bảng chéo, dữ liệu cấp doanh nghiệp hoặc một khoảng ước lượng có giải thích.

### 3.4. Tránh loại trừ sai đối thủ và giải pháp thay thế

Doanh nghiệp đang dùng phần mềm đối thủ vẫn có thể thuộc TAM và SAM nếu có vấn đề phù hợp và có khả năng chuyển đổi. Không tự trừ toàn bộ khách hàng đối thủ khỏi SAM chỉ vì họ đã mua một sản phẩm.

Tuy nhiên, chi phí chuyển đổi, hợp đồng còn hiệu lực, thói quen dùng bảng tính và sự hài lòng với cách làm hiện tại đều ảnh hưởng khả năng giành khách hàng. Những yếu tố này cần đi vào mô hình SOM: tỷ lệ chấp nhận thử, thời gian ra quyết định, tỷ lệ chuyển đổi và mức giữ chân.

Tương tự, một doanh nghiệp đang làm thủ công có thể thuộc TAM dù chưa chi cho phần mềm. Khi đó, ARPA tiềm năng phải được kiểm chứng bằng khả năng và mức sẵn sàng trả tiền, không thể suy trực tiếp từ ngân sách phần mềm hiện tại.

## 4. Đối chiếu nhiều phương pháp mà không tạo sự chắc chắn giả

### Từ trên xuống: tốt để kiểm tra trần và định nghĩa

Phương pháp từ trên xuống bắt đầu bằng tổng quy mô một thị trường rộng hơn rồi thu hẹp về danh mục cần xét:

```text
Quy mô thị trường rộng × Tỷ trọng doanh thu của danh mục phù hợp
```

Ví dụ giả định, một nguồn tổng hợp cho biết thị trường phần mềm rộng hơn đạt 5.000 tỷ đồng/năm; giả định danh mục liên quan chiếm 20% thì ước lượng từ trên xuống là 1.000 tỷ đồng/năm. Con số này thấp hơn TAM từ dưới lên 1.200 tỷ đồng/năm.

Không lấy trung bình thành 1.100 tỷ rồi xem như đã giải quyết bất đồng. Cần kiểm tra:

- Số tổng hợp là doanh thu đang phát sinh hay tiềm năng nếu toàn bộ khách hàng mua?
- Có bao gồm doanh nghiệp lớn, khách hàng nước ngoài hoặc dịch vụ triển khai không?
- Tỷ trọng 20% được đo hay chỉ là giả định?
- Có cùng năm, cùng địa lý và cùng cách tính thuế không?
- Mức giá dùng trong phép tính từ dưới lên có cao hơn mức có thể thu thực tế không?

Hai phương pháp có thể khác nhau vì một bên đo chi tiêu hiện hữu, một bên đo nhu cầu tiềm năng. Khi chưa thống nhất khái niệm, chúng chưa phải hai phép đo cùng một đại lượng.

### Từ mẫu quan sát ra tổng thể: phải hiểu cách chọn mẫu

Nhóm có thể khảo sát một danh sách doanh nghiệp, xác định tỷ lệ đủ điều kiện rồi mở rộng ra tổng thể. Cách này hữu ích khi có khung lấy mẫu tương đối tốt và quy tắc phân loại rõ ràng.

Nếu chỉ khảo sát khách tự để lại thông tin sau một hội thảo phần mềm, mẫu có thể nghiêng về người quan tâm công nghệ và đang có nhu cầu. Không được mặc định tỷ lệ phù hợp hoặc sẵn sàng mua của mẫu đó đại diện cho toàn thị trường.

Để sử dụng kết quả, cần ghi ít nhất: ai được mời, ai trả lời, nhóm nào thiếu vắng, câu hỏi đo hành vi hay ý định và dữ liệu được thu vào thời điểm nào. Phân tầng theo nhóm khách hàng có thể giúp kiểm tra khác biệt, nhưng không tự khắc phục một mẫu thuận tiện thành mẫu đại diện.

### Phối hợp ba góc nhìn

| Góc nhìn | Đóng góp tốt nhất | Điểm cần cảnh giác |
|---|---|---|
| Từ dưới lên | Làm rõ số tài khoản, đơn vị mua và khả năng thu tiền | Tổng số tài khoản có thể sai hoặc bị đếm trùng |
| Từ trên xuống | Kiểm tra quy mô rộng và tìm bất nhất định nghĩa | Danh mục quá rộng, tỷ trọng phân bổ thiếu bằng chứng |
| Quan sát khách hàng/kênh | Kiểm tra nhu cầu, giá, hành vi mua và khả năng tiếp cận | Mẫu thiên lệch, ý định không thành hành vi |

Hai báo cáo cùng chép một bộ dữ liệu gốc không phải hai bằng chứng độc lập. Nên truy đến nguồn gốc và cách thu thập trước khi tăng mức tin cậy chỉ vì thấy nhiều nơi nhắc lại cùng một con số.

## 5. Xây SOM từ khả năng giành khách hàng thực tế

SOM cần có thời hạn. Ví dụ dưới đây ước lượng **khách hàng đang trả phí ở cuối tháng 12 của Hẹn Gọn**, xuất phát từ 0 khách hàng. Không có khách hàng cũ được cộng vào, không có nâng cấp gói và không có mở rộng nhiều địa điểm.

### 5.1. Mô hình phễu hai kênh

Giả định kênh bán trực tiếp có:

- 2 nhân sự bán hàng hoạt động đủ 12 tháng.
- Mỗi người xử lý 20 cơ hội đủ điều kiện mỗi tháng.
- 25% cơ hội đủ điều kiện trở thành khách hàng trả phí và có thể triển khai trong kỳ.

Cơ hội đủ điều kiện là một doanh nghiệp duy nhất thuộc SAM, có vấn đề phù hợp, có đầu mối mua và có khả năng ra quyết định trong kỳ. Con số 20 là giả định đầu vào của mô hình, không tự sinh ra chỉ vì đã tuyển nhân sự. Kế hoạch cần chứng minh có đủ nguồn tạo các cơ hội này.

```text
Cơ hội trực tiếp = 2 × 20 × 12 = 480
Khách hàng mới từ kênh trực tiếp = 480 × 25% = 120
```

Kênh đối tác có 400 đầu mối doanh nghiệp duy nhất, 30% thành cơ hội đủ điều kiện và 25% số cơ hội đó thành khách trả phí:

```text
Cơ hội đối tác = 400 × 30% = 120
Khách hàng mới từ đối tác = 120 × 25% = 30
```

Giả định đã khử trùng lặp giữa hai kênh và tỷ lệ chuyển đổi đã phản ánh chu kỳ bán hàng trong kỳ:

```text
Tổng khách hàng mới có thể tạo từ phễu = 120 + 30 = 150
```

Nếu đối tác giới thiệu một khách hàng mà nhân sự bán hàng trực tiếp cũng đang theo đuổi, đó vẫn chỉ là một tài khoản mua. Có thể ghi nhận nhiều điểm chạm để đánh giá kênh, nhưng không cộng thành hai khách hàng trong SOM.

### 5.2. Kiểm tra giới hạn triển khai

Giả định đội vận hành triển khai được tối đa 30 khách hàng mỗi quý, tức 120 khách hàng trong 12 tháng. Các khách hàng ký mới cần triển khai xong mới bắt đầu trả phí. Tình huống đơn giản này giả định phễu được phân bổ đủ sớm và tương đối đều, nên có thể dùng giới hạn năm:

```text
Khách hàng mới bắt đầu trả phí trong kỳ
    = min(150 khách hàng từ phễu, 120 chỗ triển khai)
    = 120 khách hàng
```

Trong kế hoạch thực, cần lập theo tháng hoặc quý. Năng lực rảnh ở quý đầu không tự động chuyển thành năng lực ở quý cuối. Khách ký vào cuối tháng 12 cũng có thể chưa kịp triển khai và không thuộc khách hàng đang trả phí tại thời điểm chốt.

Năng lực bán, năng lực triển khai và năng lực hỗ trợ là những ràng buộc khác nhau. Một phép `min` chỉ là mô hình rút gọn sau khi các mốc thời gian và ràng buộc có thể phối hợp được.

### 5.3. Từ khách hàng mới sang khách hàng đang trả phí cuối kỳ

Giả định 90% trong tổng số khách hàng mới triển khai còn trả phí ở cuối tháng 12, tính bình quân có trọng số theo thời điểm gia nhập:

```text
Khách hàng trả phí cuối kỳ = 120 × 90% = 108
```

Tỷ lệ 90% trong ví dụ là giả định tổng hợp của cả lịch thu hút khách và duy trì đến cuối kỳ. Nó **không đồng nghĩa với tỷ lệ giữ chân 12 tháng của từng khách hàng**. Một khách gia nhập tháng 11 chỉ có thời gian quan sát rất ngắn; không được áp cùng một số tháng rủi ro rời bỏ như khách gia nhập tháng 1.

Mô hình chi tiết hơn dùng nhóm khách theo tháng gia nhập, thường gọi là cohort:

```text
Khách trả phí cuối kỳ
    = Σ [Khách mới bắt đầu trả phí ở tháng m × Tỷ lệ còn trả phí từ tháng m đến cuối kỳ]
```

Chỉ dùng bình quân 90% khi đã nói rõ đó là giả định rút gọn. Khi có dữ liệu thực, thay bằng đường duy trì của các nhóm khách và thời gian sử dụng tương ứng.

### 5.4. Diễn đạt SOM bằng tài khoản và doanh thu

```text
SOM cuối tháng 12 theo tài khoản = 108 khách hàng đang trả phí

Doanh thu thuê bao cuối kỳ quy đổi theo năm
    = 108 × 6.000.000
    = 648.000.000 đồng/năm
    = 648 triệu đồng/năm

Tỷ lệ SOM/SAM theo tài khoản
    = 108 / 40.000
    = 0,27%
```

Vì mọi tài khoản trong ví dụ dùng cùng ARPA, tỷ lệ SOM/SAM theo doanh thu quy đổi năm cũng là 0,27%. Nếu cơ cấu khách hàng hoặc giá của SOM khác SAM, hai tỷ lệ này có thể khác nhau.

Giá trị thuê bao cuối kỳ quy đổi năm thường được gọi là ARR, Annual Recurring Revenue. Trong bài này, ARR chỉ gồm phí thuê bao định kỳ, không gồm phí triển khai một lần. **648 triệu đồng ARR cuối kỳ không có nghĩa đã thu được 648 triệu đồng trong 12 tháng đầu.** Khách bắt đầu trả phí ở các tháng khác nhau, có thể trả trước, rời bỏ hoặc được giảm giá.

Muốn ước lượng doanh thu trong kỳ, phải lập theo từng tháng với số tài khoản và mức phí thực tế của tháng đó. Muốn ước lượng tiền thu, cần thêm lịch thanh toán, công nợ và hoàn tiền. Ba đại lượng doanh thu trong kỳ, ARR cuối kỳ và tiền thu không được dùng thay nhau.

### 5.5. Tách SOM khỏi mục tiêu được giao

Nếu lãnh đạo đặt mục tiêu 200 khách hàng cuối năm, đó là một mục tiêu cần tìm điều kiện để đạt. Nó không biến dự báo 108 thành 200.

Để giữ 200 khách hàng cuối kỳ với giả định duy trì tổng hợp 90%, cần ít nhất khoảng 223 khách hàng mới bắt đầu trả phí. Mô hình hiện chỉ tạo được 150 khách từ phễu trước ràng buộc, và triển khai được 120. Cả nguồn khách lẫn năng lực triển khai đều cần thay đổi. Chỉ tăng ngân sách quảng bá mà không giải quyết triển khai sẽ không đủ.

Không làm tròn các kết quả kỳ vọng ở mọi bước rồi tiếp tục nhân. Giữ số chưa làm tròn trong mô hình; làm tròn khi trình bày và giải thích khi số khách nguyên tạo ra ngưỡng nguồn lực.

## 6. Kiểm tra giả định đầu vào bằng sổ giả định

Một bảng tính có công thức đúng vẫn có thể tạo ra kết luận sai nếu đầu vào yếu. Mỗi đầu vào quan trọng cần có nguồn, định nghĩa và cách bị bác bỏ.

### 6.1. Mẫu sổ giả định

| Mã | Giả định trong mô hình | Loại bằng chứng cần tìm | Rủi ro nếu sai | Cách kiểm tra tiếp |
|---|---|---|---|---|
| A1 | Có 200.000 doanh nghiệp thuộc TAM | Danh sách hoặc thống kê có năm, đơn vị đếm và tiêu chí ngành phù hợp | TAM và SAM sai quy mô | Đối chiếu khung dữ liệu, loại trùng doanh nghiệp/địa điểm |
| A2 | 50% doanh nghiệp có một địa điểm | Dữ liệu phân loại hoặc mẫu phù hợp tổng thể | Lọc SAM quá rộng hoặc quá hẹp | Kiểm tra định nghĩa địa điểm và nhóm không được bao phủ |
| A3 | 50% nhóm một địa điểm có đủ lịch hẹn | Hành vi vận hành, nhật ký hoặc quan sát quy trình | Nhu cầu thực thấp hơn ước lượng | Đo lượng lịch hẹn và hệ quả của vấn đề trong nhóm đúng tiêu chí |
| A4 | 80% nhóm đã qua bộ lọc phù hợp phiên bản đầu | Đánh giá yêu cầu, thử nghiệm quy trình | SAM chứa khách cần tính năng chưa có | Dùng tiêu chí chấp nhận và thử quy trình với khách đa dạng |
| A5 | ARPA 6 triệu đồng/năm | Kết quả chào giá, thử nghiệm trả phí, hợp đồng thực | Mọi lớp doanh thu bị phóng đại | Kiểm tra mức giá, chiết khấu, gói và ai có quyền chi |
| A6 | 20 cơ hội đủ điều kiện/người/tháng | Dữ liệu tạo cơ hội và khả năng xử lý theo kênh | SOM không đạt vì thiếu đầu vào | Chạy một chu kỳ tìm khách có đo thời gian và chất lượng |
| A7 | Tỷ lệ thắng trực tiếp 25% | Cơ hội đã có đủ thời gian ra quyết định | SOM cao do chốt mẫu quá sớm | Theo dõi cả thắng, thua và cơ hội chưa kết thúc |
| A8 | Triển khai 30 khách/quý | Thời gian triển khai, nhân lực và công việc hỗ trợ | Có hợp đồng nhưng chưa tạo doanh thu | Thử triển khai nhiều khách trong điều kiện gần thực tế |
| A9 | Duy trì tổng hợp cuối kỳ 90% | Nhóm khách theo tháng gia nhập và trạng thái trả phí | Nhầm khách đăng ký với khách còn trả tiền | Theo dõi trả phí, sử dụng và lý do rời bỏ theo nhóm |

Trong ví dụ này, tất cả các mã đều chưa có bằng chứng thực tế vì số liệu được tạo cho học tập. Khi dùng cho một sản phẩm thật, không điền “đã xác minh” chỉ vì một giả định xuất hiện trong bảng.

### 6.2. Sáu phép kiểm đầu vào

**Kiểm tra định nghĩa.** “Cơ sở”, “doanh nghiệp đang hoạt động”, “người dùng tích cực” và “khách hàng trả phí” có thể mô tả các tổng thể rất khác nhau. Viết lại định nghĩa cạnh con số.

**Kiểm tra thời điểm.** Một thống kê cũ có thể không còn phù hợp khi số doanh nghiệp, giá hoặc hành vi mua thay đổi. Ghi kỳ dữ liệu, ngày truy xuất và lý do vẫn dùng được. Không chỉ ghi ngày tải báo cáo.

**Kiểm tra phạm vi.** Nguồn có bao phủ đúng địa lý, quy mô khách hàng và loại sản phẩm không? Phần dữ liệu bị thiếu có thể làm lệch kết quả theo hướng nào?

**Kiểm tra mẫu số.** Tỷ lệ mua được tính trên khách đã tham gia dùng thử hay trên tất cả đầu mối? “25% chuyển đổi” không có ý nghĩa nếu không biết điểm bắt đầu và điểm kết thúc.

**Kiểm tra hành vi và lời nói.** “Có thể cân nhắc mua” là tín hiệu khác với đặt lịch dùng thử, dùng thường xuyên và thanh toán. Không gán cùng trọng lượng cho tất cả các loại tín hiệu. Một khoản thanh toán thử cũng chưa chứng minh khách hàng sẽ tiếp tục gia hạn.

**Kiểm tra khả năng chuyển giao.** Dữ liệu từ khách thân thiết, một nhân sự bán hàng rất giỏi hoặc một đối tác đặc biệt chưa chắc lặp lại ở quy mô lớn hơn. Cần chỉ rõ điều kiện mà kết quả được kỳ vọng tái diễn.

### 6.3. Thiết kế một phép kiểm có thể làm thay đổi quyết định

Một kế hoạch kiểm chứng nên nêu trước:

1. Giả định nào đang được kiểm tra và ảnh hưởng đến quyết định nào.
2. Nhóm khách đủ điều kiện và cách tìm họ.
3. Hành vi sẽ quan sát, đơn vị đo và khoảng thời gian quan sát.
4. Ngưỡng nào khiến tiếp tục, điều chỉnh hoặc dừng thử nghiệm.
5. Những hạn chế nào khiến kết quả chưa đủ đại diện.

Ví dụ, để kiểm tra giả định giá, có thể thử chào gói 6 triệu đồng/năm cho một nhóm doanh nghiệp đúng phân khúc, ghi nhận người có quyền mua, đề xuất giá, kết quả và lý do từ chối. Không cần coi mức giá đã được xác nhận chỉ vì người dùng thích bản trình diễn.

Ngưỡng thử nghiệm phải được giải thích từ yêu cầu kinh doanh và độ bất định chấp nhận được. Không có quy tắc chung rằng phỏng vấn một số lượng cố định hay có vài người trả tiền là đủ để xác nhận TAM, SAM hoặc khả năng mở rộng toàn bộ kênh bán.

## 7. Phân tích độ nhạy và kịch bản

### 7.1. Thay đổi từng biến để tìm giả định quyết định kết quả

Giữ các biến khác như mô hình cơ sở của Hẹn Gọn:

| Thay đổi một đầu vào | Kết quả mới | Điều rút ra |
|---|---|---|
| ARPA giảm từ 6 xuống 4,8 triệu đồng/năm | SAM từ 240 xuống 192 tỷ đồng/năm; ARR SOM từ 648 xuống 518,4 triệu đồng/năm | Giá ảnh hưởng trực tiếp đến cả quy mô cơ hội và kết quả kinh doanh |
| Số tài khoản SAM giảm từ 40.000 xuống 30.000 | SAM còn 180 tỷ đồng/năm; SOM vẫn 108 tài khoản nếu phễu hiện tại vẫn đủ | SOM ngắn hạn chưa chắc giảm tỷ lệ thuận với SAM |
| Tỷ lệ thắng trực tiếp giảm từ 25% xuống 15%, kênh đối tác giữ nguyên | Phễu còn 72 + 30 = 102 khách; cuối kỳ kỳ vọng 91,8 khách; ARR 550,8 triệu đồng/năm | Khi phễu thấp hơn năng lực triển khai, chuyển đổi trở thành ràng buộc |
| Tỷ lệ thắng trực tiếp tăng từ 25% lên 35%, kênh đối tác giữ nguyên | Phễu đạt 168 + 30 = 198 khách; cuối kỳ vẫn 108 khách; ARR vẫn 648 triệu đồng/năm | Tăng chuyển đổi riêng lẻ chưa làm tăng kết quả khi triển khai vẫn giới hạn ở 120 |
| Năng lực triển khai tăng từ 120 lên 160 khách/năm | Triển khai được 150 khách từ phễu; cuối kỳ kỳ vọng 135 khách; ARR 810 triệu đồng/năm | Sau khi mở rộng triển khai, phễu bán trở thành giới hạn tiếp theo |
| Tỷ lệ duy trì tổng hợp giảm từ 90% xuống 80% | Cuối kỳ còn 96 khách; ARR 576 triệu đồng/năm | Thu hút khách không bù được mọi vấn đề duy trì |

Số 91,8 hoặc 135 trong bảng là giá trị kỳ vọng của mô hình, không phải lời hứa về kết quả. Một mô hình xác định vẫn chưa mô tả đầy đủ độ biến động của kết quả thực tế.

Điều cần chú ý không chỉ là biến nào làm con số thay đổi nhiều, mà còn là **biến nào làm lựa chọn thay đổi**. Nếu cả kịch bản giá thấp lẫn giá cơ sở đều không đủ trả chi phí phục vụ, quyết định có thể là thu hẹp phân khúc, đổi gói hoặc thay cách triển khai chứ không phải tiếp tục tinh chỉnh chữ số của TAM.

### 7.2. Xây kịch bản nhất quán thay vì chọn mọi giá trị thuận lợi

Kịch bản thận trọng, cơ sở và thuận lợi nên mô tả những trạng thái kinh doanh có thể xảy ra. Không chỉ giảm hoặc tăng đồng loạt 20% rồi coi đó là ba dự báo độc lập.

Ví dụ, giảm giá có thể làm chuyển đổi tăng nhưng doanh thu mỗi tài khoản giảm; nhắm khách lớn hơn có thể tăng ARPA nhưng kéo dài chu kỳ bán và tăng công triển khai. Những liên hệ này cần được thể hiện, không giữ mọi hệ quả thuận lợi và bỏ mọi hệ quả bất lợi.

Đối với SOM, mỗi kịch bản nên có cùng cấu trúc: nguồn cơ hội, chuyển đổi trong kỳ, năng lực triển khai theo thời gian, duy trì, giá và chi phí nguồn lực. Nếu kịch bản thuận lợi cần thêm nhân sự, phải nói rõ đó là phương án có đầu tư bổ sung chứ không phải kết quả tốt hơn với nguồn lực không đổi.

Khoảng “thấp đến cao” dựa trên giả định không tự trở thành khoảng tin cậy thống kê. Chỉ gọi là khoảng tin cậy khi có phương pháp thống kê, dữ liệu và điều kiện áp dụng phù hợp.

## 8. Dùng kết quả để định vị, ưu tiên và lập lộ trình

### Chọn phân khúc khởi đầu bằng khả năng thắng

Hai phân khúc có thể có SAM khác nhau rất nhiều. Phân khúc lớn hơn chưa chắc phù hợp để ra mắt trước nếu khó tiếp cận, yêu cầu nhiều tích hợp hoặc chi phí chuyển đổi cao. Có thể ưu tiên một phân khúc hẹp hơn nhưng vấn đề rõ, người quyết định mua dễ xác định và triển khai lặp lại được.

TAM cho thấy trần cơ hội trong định nghĩa đã chọn. SAM cho biết sự phù hợp của phạm vi giải pháp. SOM giúp kiểm tra tính khả thi của bước đi đầu tiên. Cần xem cả ba cùng lợi ích người dùng, chi phí phục vụ và định vị trước đối thủ.

### Đừng ưu tiên tính năng chỉ vì làm SAM lớn hơn

Giả sử tính năng quản lý chuỗi mở ra thêm nhiều doanh nghiệp vào SAM. Nếu xây tính năng mất nhiều tháng, triển khai phức tạp và chưa có kênh tiếp cận người mua, SOM 12 tháng có thể không tăng, thậm chí giảm vì trì hoãn ra mắt.

Trong mô hình Hẹn Gọn, ràng buộc cơ sở là triển khai. Một cải tiến giúp cấu hình và nhập dữ liệu nhanh hơn có thể đáng ưu tiên hơn tính năng mở rộng phân khúc, dù không làm TAM tăng. Cần thử xem cải tiến có thật sự giảm thời gian triển khai mà vẫn duy trì chất lượng và khả năng sử dụng hay không.

### Gắn giả định với mốc quyết định

Một lộ trình hợp lý có thể đặt các mốc học hỏi trước mốc mở rộng:

- Trước khi chốt gói giá: có bằng chứng hành vi mua ở mức giá dự kiến.
- Trước khi tăng nguồn tạo cơ hội: có dữ liệu chuyển đổi đủ chu kỳ và năng lực triển khai phù hợp.
- Trước khi mở phân khúc: có bằng chứng vấn đề tương tự, yêu cầu mới nằm trong khả năng cung cấp và có đường tiếp cận người mua.
- Sau ra mắt: so mô hình với khách thực, tách sai số do số lượng cơ hội, chuyển đổi, thời gian triển khai, giá và duy trì.

Không nên cập nhật toàn bộ mô hình một cách khó truy vết khi kết quả lệch. Giữ lại phiên bản dự báo, ghi giả định nào thay đổi và bằng chứng mới nào làm thay đổi đó cần thiết. Cách làm này giúp nhóm học từ chênh lệch thay vì chỉ sửa bảng tính cho khớp kết quả.

### Một cách trình bày ngắn cho buổi ra quyết định

> Với dữ liệu giả định hiện tại, cơ hội thuê bao hằng năm của thị trường đã định nghĩa là 1.200 tỷ đồng TAM và 240 tỷ đồng SAM. Kế hoạch nguồn lực hiện tại tạo SOM cuối tháng 12 khoảng 108 tài khoản đang trả phí, tương đương 648 triệu đồng ARR. Đây chưa phải dự báo đã được xác thực. Năng lực triển khai giới hạn tăng trưởng trước khi phễu bán được sử dụng hết; mức giá, khả năng tạo cơ hội và duy trì vẫn cần kiểm chứng bằng dữ liệu thực.

Kèm theo câu trình bày đó phải có mô hình, sổ giả định và các quyết định đang chờ bằng chứng. Không chỉ đưa ba vòng tròn chứa con số rồi bỏ đi mọi điều kiện tính toán.

## 9. Sản phẩm mẫu: hồ sơ quyết định Hẹn Gọn

**Bối cảnh ra quyết định:** Nhóm Hẹn Gọn cần chọn ưu tiên trước khi tăng ngân sách tạo cơ hội. Hồ sơ dưới đây tổng hợp tình huống xuyên suốt thành một đầu ra mà người quản lý sản phẩm có thể mang vào buổi rà soát, không bổ sung dữ liệu thị trường thật.

### Dữ kiện đầu vào và bản tính có thể dựng lại

| Hạng mục | Đầu vào đã quy ước | Kết quả mô hình cơ sở |
|---|---|---|
| Đơn vị và kỳ | Một thuê bao/doanh nghiệp; SOM chốt cuối tháng 12, bắt đầu từ 0 | Không cộng nhân viên hoặc khách cũ vào số tài khoản |
| TAM | 200.000 doanh nghiệp; ARPA 6 triệu đồng/năm | 1.200 tỷ đồng/năm |
| SAM | Lọc tuần tự 50%, 50%, 80% trên nhóm ngay trước | 40.000 tài khoản; 240 tỷ đồng/năm |
| Phễu đã loại trùng | Trực tiếp: 2 × 20 × 12 × 25%; đối tác: 400 × 30% × 25% | 120 + 30 = 150 khách có thể triển khai trong kỳ |
| Thực thi | Tối đa 30 lượt triển khai/quý; giả định cơ hội đến đủ sớm | 120 khách mới bắt đầu trả phí trong năm |
| Duy trì và SOM | Duy trì tổng hợp 90% ở cuối kỳ | 108 khách còn trả phí; ARR 648 triệu đồng/năm |

### Đầu ra hoàn chỉnh: bản ghi quyết định và điều kiện nghiệm thu

**Quyết định đề xuất:** Giữ phân khúc doanh nghiệp một địa điểm trong phạm vi phiên bản đầu; ưu tiên thử cải tiến triển khai trước khi tăng quy mô tạo cơ hội. Chưa cam kết mục tiêu 200 khách cuối kỳ. Chủ trì cập nhật mô hình là người quản lý sản phẩm; người phụ trách bán hàng xác minh phễu, người phụ trách vận hành xác minh lịch và chất lượng triển khai.

| Quy tắc | Điều kiện quan sát | Hành động và cách ghi nhận đầu ra |
|---|---|---|
| R1: Dùng mô hình cơ sở | Phễu 150 khách là tài khoản duy nhất; lịch triển khai dùng được 120 lượt; duy trì 90% | Ghi SOM kỳ vọng 108 khách và ARR 648 triệu; đính kèm sổ A1–A9 với trạng thái chưa xác minh |
| R2: Kiểm tra hướng cải tiến | Có phương án nâng năng lực lên 160 lượt/năm, không đổi các đầu vào khác và không giảm chất lượng | Tính lại min(150, 160) × 90% = 135 khách; ARR 810 triệu. Mức tăng kỳ vọng là 27 khách và 162 triệu ARR, chưa phải lợi nhuận tăng thêm |
| R3: Chưa được mở rộng nguồn khách | Chưa chứng minh cải tiến triển khai hoặc chưa có dữ liệu chuyển đổi đủ chu kỳ | Giữ mức thử nghiệm; đo thời gian, lỗi và hỗ trợ sau triển khai trước khi phê duyệt tăng nguồn lực |
| R4: Bác bỏ điều kiện dùng tổng năm | Cơ hội tập trung cuối kỳ hoặc triển khai bị chậm | Thay phép min theo năm bằng lịch tháng/quý; chỉ tính khách đã hoàn tất triển khai và còn trả phí ở thời điểm chốt |
| R5: Rà lại chiến lược | Bằng chứng mới làm giá, nhu cầu hoặc khả năng duy trì không đáp ứng mục tiêu kinh doanh | Lưu phiên bản cũ, sửa đúng giả định bị bác bỏ và đánh giá lại phân khúc/gói sản phẩm thay vì nâng TAM để bù sai lệch |

Ba tiêu chí chấp nhận của hồ sơ:

- **Given** tất cả số liệu vẫn là giả định, **When** chia sẻ kết quả, **Then** tài liệu ghi rõ phạm vi, đơn vị, thời hạn và không gắn nhãn “đã xác thực”.
- **Given** nguồn lực triển khai vẫn chỉ 120 lượt/năm và các giả định khác giữ nguyên, **When** phễu tăng vượt 150, **Then** SOM cơ sở vẫn không vượt 108 khách chỉ do thay đổi phễu.
- **Given** có khách hàng xuất hiện ở cả hai kênh, **When** hợp nhất danh sách, **Then** dùng định danh doanh nghiệp để tính một tài khoản duy nhất trước khi áp giới hạn triển khai.

### Vì sao thiết kế hồ sơ như vậy?

1. **Một đơn vị mua xuyên suốt:** Bảng nối từ doanh nghiệp đến thuê bao giúp kiểm tra quan hệ SOM/SAM/TAM; người đọc không phải đoán tỷ lệ thị phần đang đếm nhân viên hay hợp đồng.
2. **Tách cơ hội thị trường khỏi giới hạn thực thi:** R2 chỉ thay một biến nên làm rõ triển khai đang là điểm nghẽn; mở thêm tính năng hoặc đổ thêm đầu mối vào phễu không tự tháo gỡ điểm nghẽn đó.
3. **Quyết định có điều kiện thay cho cam kết chắc chắn:** R3 và R5 nối giả định với bằng chứng cần có. Phần tăng ARR phải được đối chiếu chi phí cải tiến và doanh thu trong kỳ trước khi đầu tư, không coi ARR là tiền sẵn dùng.

**Nhánh ngoại lệ về thời gian:** Giả sử riêng một kịch bản kiểm tra có 150 khách đủ điều kiện nhưng tất cả chỉ sẵn sàng triển khai trong quý IV; năng lực vẫn là 30/quý và không chuyển được từ các quý trước. Khi đó chỉ tối đa 30 khách mới triển khai trong năm, không phải min(150, 120) = 120. Nếu tạm giữ duy trì tổng hợp 90% thì cuối kỳ kỳ vọng 27 khách, ARR 162 triệu đồng/năm. Tỷ lệ 90% ở đây chỉ để cô lập ảnh hưởng của lịch; mô hình thực phải đo lại duy trì phù hợp nhóm gia nhập muộn. Hồ sơ phải kích hoạt R4 và sửa lịch trước khi phát hành dự báo.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy 8 nhân viên/cơ sở nhân giá một thuê bao/cơ sở | Trộn người dùng và người mua, làm quy mô cao gấp nhiều lần | Sai: 200.000 × 8 × 6 triệu. Đúng: 200.000 doanh nghiệp × 1 thuê bao × 6 triệu khi mỗi doanh nghiệp chỉ mua một gói |
| Tính SOM bằng “1% SAM” vì tỷ lệ trông nhỏ | Bỏ qua cạnh tranh, nguồn cơ hội và khả năng thực thi; tỷ lệ nhỏ vẫn có thể không đạt | Dựng số khách theo kênh, loại trùng, giới hạn theo lịch triển khai và áp duy trì; chỉ tính tỷ lệ SOM/SAM sau cùng |
| Nhân mọi tỷ lệ khảo sát như thể độc lập | Các thuộc tính có tương quan; tỷ lệ trên toàn TAM không phải tỷ lệ trong nhóm đã lọc | Ghi mẫu số cạnh từng tỷ lệ; dùng bảng chéo hoặc dữ liệu cấp doanh nghiệp để đếm giao nhau |
| Cộng khách từ trực tiếp và đối tác không khử trùng | Một tài khoản có nhiều điểm chạm bị ghi thành hai khách, làm SOM và năng lực cần thiết cùng sai | Lưu định danh tài khoản, hợp nhất danh sách trước khi cộng; báo cáo điểm chạm ở bảng phân bổ kênh riêng |
| Dùng giới hạn 120 lượt/năm dù toàn bộ khách đến quý IV | Công suất rảnh không lưu kho được; số đã ký không đồng nghĩa đã trả phí | Lập lịch theo quý/tháng. Với 30 lượt/quý và khách chỉ đến quý IV, giới hạn triển khai trong kỳ là 30 |
| Báo 648 triệu ARR cuối kỳ là tiền đã thu năm đầu | Nhầm đại lượng tại một thời điểm với dòng doanh thu/tiền thu trong kỳ | Gắn nhãn ARR; lập lịch tài khoản, mức phí theo tháng để tính doanh thu, thêm lịch thanh toán để tính tiền thu |
| Đánh dấu giá “đã kiểm chứng” sau vài lời khen bản thử | Mẫu tự chọn và ý định mua chưa chứng minh được mức giá hay gia hạn | Ghi trạng thái bằng chứng thực có; thử chào giá với người có quyền mua, theo dõi cả từ chối, thanh toán và gia hạn trước khi nâng mức tin cậy |

## Bài thực hành

Các bài độc lập, dùng dữ liệu giả định và không cộng dồn vào Hẹn Gọn. Bài 1 luyện mô hình cơ bản, bài 2 sửa mẫu số, bài 3 xử lý lịch triển khai, bài 4 tổng hợp thành quyết định và phép kiểm.

### Bài 1. Tự xây một ước lượng có thể kiểm tra

Một sản phẩm giả định khác thu phí phần mềm theo doanh nghiệp. Tất cả số liệu dưới đây chỉ phục vụ bài tập và không cộng với tình huống Hẹn Gọn.

- TAM gồm 80.000 doanh nghiệp; mỗi doanh nghiệp mua tối đa một tài khoản.
- ARPA giả định là 3 triệu đồng/năm, chưa gồm thuế, không có phí triển khai.
- Trong TAM, 40% thuộc địa lý ra mắt. Trong nhóm này, 50% đáp ứng điều kiện sản phẩm.
- Kỳ kế hoạch là 12 tháng, bắt đầu từ 0 khách hàng.
- Nhóm bán có đủ nguồn tạo 200 cơ hội đủ điều kiện trong kỳ; 20% thành khách hàng có thể triển khai trong kỳ.
- Đối tác tạo thêm 10 khách hàng có thể triển khai trong kỳ; đã loại trùng với kênh bán.
- Năng lực triển khai tối đa 48 khách hàng/năm; giả định phân bổ thời gian phù hợp để dùng giới hạn năm.
- Tỷ lệ còn trả phí ở cuối tháng 12, bình quân có trọng số theo nhóm gia nhập, là 75% số khách mới bắt đầu trả phí.

Thực hiện các yêu cầu:

1. Tính TAM và SAM theo tài khoản và doanh thu tiềm năng một năm.
2. Tính khách hàng mới trước và sau giới hạn triển khai, khách đang trả phí cuối kỳ và ARR cuối kỳ.
3. Xác định ràng buộc cơ sở. Nếu chỉ tăng tỷ lệ thắng kênh bán từ 20% lên 30%, SOM có đổi không?
4. Chọn ba giả định cần kiểm chứng; với mỗi giả định nêu loại bằng chứng và lỗi diễn giải cần tránh.
5. Giải thích vì sao ARR cuối kỳ không thể được dùng ngay làm doanh thu thực nhận năm đầu.

### Bài 2. Sửa bộ lọc có tương quan

Một phần mềm có TAM 1.000 doanh nghiệp, giá tiềm năng 2 triệu đồng/doanh nghiệp/năm. Trong đúng 1.000 doanh nghiệp này, 600 có một địa điểm, 500 có lịch hẹn thường xuyên, nhưng chỉ 240 đồng thời có cả hai thuộc tính. Trong 240 doanh nghiệp giao nhau, 75% phù hợp quy trình sản phẩm. Một đồng nghiệp tính SAM bằng `1.000 × 60% × 50% × 75%`.

**Đầu ra yêu cầu:** Chỉ rõ mẫu số bị dùng sai, tính lại số tài khoản SAM và giá trị SAM năm, tính phần chênh lệch với phép tính của đồng nghiệp; nêu một kiểm tra dữ liệu cần làm trước khi dùng kết quả cho sản phẩm thật.

### Bài 3. Công suất rảnh không chuyển sang quý sau

Sản phẩm bắt đầu năm với 0 khách trả phí. Sau khi loại trùng và tính chuyển đổi, số khách sẵn sàng triển khai ở quý I–IV lần lượt là 10, 10, 10, 90. Mỗi quý triển khai tối đa 20 khách; không chuyển công suất giữa các quý, không có khách chờ từ năm trước. Khách chưa được triển khai được giữ trong hàng chờ. Có thể triển khai và bắt đầu trả phí ngay trong quý đó. Tạm dùng tỷ lệ còn trả phí cuối năm bình quân 90% của tổng khách đã triển khai; ARPA 4 triệu đồng/năm.

**Đầu ra yêu cầu:** Lập bảng số triển khai và hàng chờ cuối từng quý; tính SOM tài khoản và ARR cuối năm; so với cách tính sai dùng min(tổng khách, 80). Giải thích vì sao giả định duy trì tổng hợp cần được thay bằng cohort khi có dữ liệu.

### Bài 4. Chọn phương án và phép kiểm làm đổi quyết định

Một sản phẩm có SAM 5.000 tài khoản và ARPA giả định 2,4 triệu đồng/năm; bắt đầu từ 0 khách. Hai phương án ra mắt độc lập có cùng ngân sách thử nghiệm tối đa 120 triệu đồng và không phối hợp với nhau. Phương án A tạo 300 cơ hội duy nhất, thắng 30%, triển khai tối đa 60 khách và duy trì cuối kỳ 90%. Phương án B tạo 500 cơ hội duy nhất, thắng 15%, triển khai tối đa 80 khách và duy trì cuối kỳ 80%. Mọi cơ hội đều thuộc SAM, có thể chuyển đổi và triển khai đủ sớm trong kỳ 12 tháng. Chỉ tiêu cần kiểm tra là ít nhất 58 khách còn trả phí cuối năm. Chưa có bằng chứng thực cho tỷ lệ thắng và duy trì; chưa có lịch doanh thu/tiền thu.

**Đầu ra yêu cầu:** Tính SOM và ARR mỗi phương án; viết quyết định đề xuất tối đa bốn câu, chỉ rõ đạt/chưa đạt chỉ tiêu theo mô hình; chọn một giả định quan trọng của B, tính ngưỡng tối thiểu của nó để đạt chỉ tiêu khi giữ các biến khác, rồi thiết kế phép kiểm với đối tượng, hành vi quan sát và quy tắc tiếp tục/điều chỉnh. Không kết luận hòa vốn từ ARR và ngân sách.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

### Bài 1

```text
TAM tài khoản = 80.000
TAM doanh thu năm = 80.000 × 3.000.000 = 240 tỷ đồng/năm

SAM tài khoản = 80.000 × 40% × 50% = 16.000
SAM doanh thu năm = 16.000 × 3.000.000 = 48 tỷ đồng/năm

Khách từ kênh bán = 200 × 20% = 40
Khách từ hai kênh = 40 + 10 = 50
Khách mới bắt đầu trả phí = min(50, 48) = 48
Khách trả phí cuối kỳ = 48 × 75% = 36
ARR cuối kỳ = 36 × 3.000.000 = 108 triệu đồng/năm

Tỷ lệ SOM/SAM tài khoản = 36 / 16.000 = 0,225%
```

Ràng buộc cơ sở là triển khai 48 khách. Khi tỷ lệ thắng kênh bán tăng lên 30%, tổng khách từ phễu là `200 × 30% + 10 = 70`. Nếu chỉ thay đổi biến này, vẫn chỉ triển khai được 48, cuối kỳ vẫn còn 36 tài khoản trả phí và ARR vẫn 108 triệu đồng/năm.

Ba lựa chọn kiểm chứng có thể là:

- **Giá 3 triệu đồng/năm:** kiểm tra bằng chào giá và hành vi thanh toán của người có quyền mua trong đúng phân khúc; tránh dùng lời khen bản thử làm bằng chứng sẵn sàng trả tiền.
- **Tỷ lệ đủ điều kiện 50%:** kiểm tra trên nhóm thuộc địa lý ra mắt với tiêu chí sản phẩm rõ ràng; tránh lấy tỷ lệ trên toàn TAM hoặc chỉ trên khách tự tìm đến.
- **Năng lực triển khai 48 khách/năm:** kiểm tra thời gian triển khai, lịch nhân sự và hỗ trợ sau triển khai; tránh nhân tốc độ của một trường hợp dễ nhất cho cả năm.

Cũng có thể chọn khả năng tạo 200 cơ hội, tỷ lệ thắng hoặc duy trì nếu giải thích được vì sao giả định đó quan trọng với quyết định. Không có yêu cầu mọi nhóm phải ưu tiên cùng ba giả định.

ARR cuối kỳ mô tả tốc độ doanh thu thuê bao quy đổi năm của tập khách ở thời điểm chốt. Để tính doanh thu năm đầu cần biết thời điểm từng nhóm bắt đầu trả phí và mức phí trong từng tháng; để tính tiền đã thu cần thêm lịch thanh toán. Dữ kiện bài tập chưa đủ để tính hai đại lượng này.

### Bài 2

Tỷ lệ 50% là tỷ lệ có lịch hẹn trên toàn bộ 1.000 doanh nghiệp, không phải trên 600 doanh nghiệp một địa điểm. Vì vậy không được nhân trực tiếp như tỷ lệ có điều kiện. Tỷ lệ có lịch hẹn trong nhóm một địa điểm là `240 / 600 = 40%`.

- SAM đúng: `240 × 75% = 180` tài khoản; giá trị `180 × 2 triệu = 360 triệu đồng/năm`.
- Phép tính sai: `1.000 × 60% × 50% × 75% = 225` tài khoản; giá trị 450 triệu đồng/năm.
- Mức phóng đại: 45 tài khoản và 90 triệu đồng/năm, tức 25% so với SAM đúng.

Kiểm tra rằng 1.000 bản ghi là doanh nghiệp duy nhất, cùng kỳ dữ liệu và cùng phạm vi; xác minh quy tắc “lịch hẹn thường xuyên” nhất quán. Nếu 240 là số từ mẫu thuận tiện chứ không phải tổng thể đã mô tả, không coi 180 là quy mô thị trường đã được xác nhận.

### Bài 3

| Quý | Khách mới sẵn sàng | Chờ đầu quý | Triển khai trong quý | Chờ cuối quý |
|---|---:|---:|---:|---:|
| I | 10 | 0 | 10 | 0 |
| II | 10 | 0 | 10 | 0 |
| III | 10 | 0 | 10 | 0 |
| IV | 90 | 0 | 20 | 70 |

Tổng triển khai là 50 khách; SOM cuối năm kỳ vọng `50 × 90% = 45` khách; ARR `45 × 4 triệu = 180 triệu đồng/năm`. Công thức năm sai cho min(120, 80) = 80 khách triển khai, kéo theo 72 khách cuối kỳ và ARR 288 triệu. Nó cao hơn mô hình theo quý 27 khách cuối kỳ và 108 triệu ARR vì đã chuyển ngầm công suất rảnh sang quý IV. Khách ở mỗi quý có thời gian tiếp xúc với rủi ro rời bỏ khác nhau; cohort giúp thay tỷ lệ tổng hợp 90% bằng duy trì ứng với thời điểm gia nhập, tránh che lệch do lịch triển khai.

### Bài 4

| Phương án | Khách từ phễu | Khách triển khai | SOM cuối kỳ | ARR cuối kỳ | So chỉ tiêu 58 |
|---|---:|---:|---:|---:|---|
| A | 300 × 30% = 90 | min(90, 60) = 60 | 60 × 90% = 54 | 129,6 triệu đồng/năm | Thiếu 4 |
| B | 500 × 15% = 75 | min(75, 80) = 75 | 75 × 80% = 60 | 144 triệu đồng/năm | Vượt 2 |

Quyết định mẫu: “Ưu tiên kiểm chứng B vì mô hình đạt 60 khách cuối kỳ, trong khi A chỉ đạt 54 với nguồn lực đã nêu. B chỉ có khoảng đệm hai khách so với chỉ tiêu nên chưa cam kết mở rộng. Cần kiểm chứng chuyển đổi và duy trì trước khi dùng hết ngân sách thử nghiệm. Chưa kết luận hòa vốn vì ARR cuối kỳ không phải doanh thu hoặc tiền thu trong kỳ.”

Chọn **tỷ lệ thắng của B** làm biến kiểm tra: khi giữ duy trì 80% và năng lực 80, cần `min(500 × p, 80) × 80% ≥ 58`. Do ngưỡng cần thiết thấp hơn 80 lượt triển khai, `p ≥ 58 / (500 × 80%) = 14,5%`. Đây là ngưỡng kỳ vọng của mô hình, không phải bảo đảm đạt số khách nguyên trong thực tế.

Phép kiểm gợi ý: Chạy một lô 100 cơ hội thuộc SAM từ đúng kênh dự kiến của B, ghi định danh duy nhất, quyền quyết định mua, ngày mở cơ hội và kết quả trả phí sau một chu kỳ bán đầy đủ được chốt trước khi chạy. Ghi cả thắng, thua và chưa kết thúc, không chỉ đo người đồng ý dùng thử. Có 15 khách trả phí trong 100 cơ hội đủ thời gian quan sát cho tỷ lệ quan sát 15%, nhưng chưa chứng minh tỷ lệ thật chắc chắn vượt 14,5%. Nếu tỷ lệ quan sát thấp hơn 14,5%, điều chỉnh giả định và quy mô thử trước khi mở rộng; nếu từ ngưỡng trở lên, tiếp tục một lô kiểm chứng và theo dõi duy trì theo cohort, không tự chuyển thành cam kết toàn năm. Lô 100 là quy mô thử minh họa cần cân đối chi phí và độ bất định, không phải quy tắc cỡ mẫu chung; các trường hợp chưa đủ thời gian quan sát phải được báo riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao doanh nghiệp đang dùng sản phẩm đối thủ vẫn có thể thuộc SAM của giải pháp mới?
2. Khi nào có thể nhân nhiều tỷ lệ lọc mà không phải giả định chúng độc lập?
3. Nếu cùng tăng tỷ lệ thắng nhưng SOM không tăng, cần kiểm tra điều gì trước khi tăng ngân sách tìm khách?
4. Vì sao tỷ lệ SOM/SAM theo tài khoản có thể khác tỷ lệ theo doanh thu quy đổi năm?
5. “Duy trì tổng hợp cuối kỳ 90%” khác tỷ lệ giữ chân 12 tháng của từng nhóm khách ở điểm nào?
6. Hai báo cáo dẫn cùng một bộ số liệu có làm đầu vào được kiểm chứng độc lập hai lần không? Cần ghi gì để đánh giá chúng?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. SAM xét sự phù hợp với phạm vi giải pháp, không chỉ xét danh sách khách chưa từng mua. Khách của đối thủ vẫn có thể chuyển đổi; sự hài lòng, hợp đồng và chi phí chuyển đổi phải ảnh hưởng SOM qua khả năng thắng và thời gian bán, không tự động loại toàn bộ họ khỏi SAM.
2. Có thể nhân khi mỗi tỷ lệ là tỷ lệ có điều kiện trên đúng nhóm vừa vượt bộ lọc trước, hoặc có căn cứ thích hợp cho tính độc lập. Các tỷ lệ lấy riêng trên toàn thị trường không đủ điều kiện này; phải kiểm tra giao nhau hoặc bảng chéo.
3. Kiểm tra năng lực triển khai, thời điểm khách sẵn sàng và khả năng hỗ trợ/duy trì. Khi công suất đã đầy, tăng thắng chỉ làm hàng chờ lớn hơn; cần sửa giới hạn đang thực sự chặn khách bắt đầu trả phí.
4. Nếu nhóm khách giành được có ARPA khác bình quân SAM, cùng một số tài khoản sẽ mang tỷ trọng doanh thu khác. Chỉ khi dùng cùng cơ cấu giá/giá trị mỗi tài khoản mới có thể kỳ vọng hai tỷ lệ bằng nhau.
5. Duy trì tổng hợp gộp khách gia nhập ở nhiều thời điểm nên có thời gian quan sát khác nhau. Giữ chân 12 tháng đòi hỏi mỗi nhóm đã có đủ 12 tháng theo dõi; dùng tỷ lệ gộp thay cho nó có thể che rời bỏ dài hạn.
6. Không, đó có thể chỉ là cùng một bằng chứng được dẫn lại. Cần truy nguồn gốc, kỳ dữ liệu, đơn vị đếm, phạm vi bao phủ và phương pháp thu thập; số nơi trích dẫn không thay thế chất lượng hoặc tính độc lập của dữ liệu.

</details>

## Checklist nghiệm thu

- [ ] Câu định nghĩa thị trường nêu rõ vấn đề, đối tượng, địa lý và mô hình thu tiền.
- [ ] Đơn vị doanh nghiệp, địa điểm, người dùng và tài khoản mua được phân biệt; dữ liệu đã kiểm tra trùng.
- [ ] TAM và SAM dùng cùng mốc quy mô, tiền tệ, cách tính thuế và kỳ giá trị; các khác biệt được ghi rõ.
- [ ] Mỗi tỷ lệ lọc có mẫu số xác định; các thuộc tính tương quan được kiểm tra bằng tỷ lệ có điều kiện hoặc giao nhau.
- [ ] ARPA có đơn vị năm/tháng rõ ràng, phân biệt giá niêm yết với mức sau chiết khấu và cơ cấu gói.
- [ ] SOM nêu thời hạn, khách đầu kỳ và trạng thái khách được tính ở thời điểm chốt.
- [ ] Phễu theo kênh đã loại trùng và chỉ tính chuyển đổi có thể hoàn tất trong kỳ.
- [ ] Lịch triển khai theo tháng/quý chứng minh được số khách bắt đầu trả phí; không chuyển công suất rảnh trái giả định.
- [ ] Duy trì tổng hợp được gắn nhãn hoặc thay bằng cohort; khách mới triển khai không tự coi là còn trả phí cuối kỳ.
- [ ] ARR cuối kỳ, doanh thu trong kỳ và tiền thu được tách riêng; không dùng ARR để khẳng định hòa vốn.
- [ ] Sổ giả định có nguồn/kỳ/phạm vi hoặc nhãn giả định học tập, và có phép kiểm cho các đầu vào làm thay đổi quyết định.
- [ ] Có kịch bản biên, phiên bản mô hình và mốc rà soát; quyết định mở rộng nêu điều kiện bằng chứng thay vì chỉ chọn phần trăm thị phần.

## Kết luận

Một ước lượng TAM, SAM, SOM tốt cho phép người khác dựng lại phép tính và chỉ ra điều gì cần đúng để kết luận giữ nguyên. Hãy chốt đơn vị mua, phạm vi và kỳ đo trước; tính từ số khách và mô hình thu tiền; dựng SOM từ phễu, năng lực thực thi và duy trì; sau đó dùng bằng chứng và độ nhạy để quyết định cần học gì tiếp. Con số nhỏ nhưng có đường đạt được rõ ràng hữu ích hơn con số lớn không có giả định kiểm tra được.

## Tài liệu tham khảo

- [MIT Orbit Knowledgebase — How do I estimate the market size of a given market?](https://orbit-kb.mit.edu/hc/en-us/articles/204854316-How-do-I-estimate-the-market-size-of-a-given-market-/)  
  Tra cứu cách ước lượng quy mô thị trường từ dữ liệu sẵn có và đánh giá độ tin cậy nguồn; dùng để phản biện đầu vào TAM, không lấy số minh họa trong bài làm số liệu thật.
- [U.S. Small Business Administration — Plan your business, mục Market research and competitive analysis](https://www.sba.gov/counseling/plan-your-business/)  
  Tra cứu câu hỏi về nhu cầu, quy mô, địa lý, giá và cạnh tranh, cùng cách kết hợp dữ liệu có sẵn với nghiên cứu trực tiếp khách hàng khi kiểm tra giả định.
- [U.S. Census Bureau — Statistics of U.S. Businesses](https://www.census.gov/programs-surveys/susb.html)  
  Tra cứu phạm vi thống kê doanh nghiệp/cơ sở, dữ liệu theo ngành và quy mô doanh nghiệp, cùng tài liệu phương pháp để luyện kiểm tra đơn vị đếm và độ bao phủ. Đây là nguồn Hoa Kỳ, không dùng để xác nhận số doanh nghiệp Việt Nam trong tình huống giả định.
