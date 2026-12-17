# Miễn giảm theo chương trình và giới hạn áp dụng đồng thời

> **Trọng tâm bài học:** Phân tích một quyết định miễn giảm có thể tái hiện được từ tập dòng đủ điều kiện, tổ hợp cho phép, thứ tự tính, trần và phiên bản chính sách. **Nguyên tắc cốt lõi:** Chốt và đảo đúng phân bổ gốc, đồng thời đối chiếu riêng giảm giá, trách nhiệm từng bên và tiền thực nhận để không giảm hoặc hoàn hai lần.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt miễn giảm, điều chỉnh giá nguồn, tài trợ và phần từng bên chịu trong một chứng từ giả lập.
2. Tính và so sánh các tổ hợp miễn giảm theo đúng phạm vi, thứ tự, trần và quy tắc phân bổ số dư.
3. Thiết kế bản ghi quyết định có phiên bản, lý do chọn/loại và liên kết đủ để tái hiện phép tính đã chốt.
4. Viết tiêu chí nghiệm thu cho biên hiệu lực, xem thử, chốt đồng thời và gửi lại yêu cầu chống lặp.
5. Đối chiếu hủy toàn bộ hoặc một phần dòng đã thu với khoản phải thu, phải hoàn và tiền giữ lại của từng bên.

## 1. Phạm vi nghiệp vụ

Một dòng giá niêm yết chưa cho biết số tiền cuối cùng phải thu. Cơ sở y tế có thể xây dựng chương trình miễn giảm theo thời gian, cơ sở, dịch vụ hoặc thỏa thuận giả lập. Khó khăn không chỉ nằm ở phép tính phần trăm mà còn ở việc trả lời nhất quán: chương trình nào được chọn, chương trình nào được cộng dồn, giới hạn nào chặn phép tính và phiên bản nào giải thích số tiền đã chốt.

Bài học tập trung vào danh mục giá, quyết định áp dụng miễn giảm, phân bổ số tiền và dấu vết điều chỉnh trong vận hành. Tất cả tên chương trình, mã, thời gian, điều kiện, bên chi trả và số tiền dưới đây đều là dữ liệu mô phỏng. Đây không phải điều kiện hưởng quyền lợi thực tế, tư vấn y tế, tài chính hay pháp lý, và không thực hiện giao dịch thật.

Cần tách rõ các đối tượng:

| Đối tượng | Ý nghĩa trong bài |
|---|---|
| Hồ sơ người bệnh | Định danh chủ thể; không phải một lần được dùng ưu đãi |
| Lịch hẹn | Dự kiến thời gian phục vụ; chưa phải bằng chứng dịch vụ đã phát sinh |
| Lượt khám | Ngữ cảnh hoạt động, có thể chứa nhiều chỉ định và nhiều chứng từ |
| Chỉ định/dòng dịch vụ | Nguồn xác định dịch vụ, số lượng, trạng thái và đơn giá được xét |
| Kết quả | Đầu ra gắn với dịch vụ, có phiên bản riêng; sửa kết quả không tự tạo miễn giảm |
| Quyết định miễn giảm | Bản ghi các điều kiện, tổ hợp chương trình, giới hạn và phân bổ đã dùng |
| Khoản phải thu/thanh toán | Nghĩa vụ và tiền thực nhận của từng bên; không đồng nhất với miễn giảm |

Hai lịch hẹn trùng hoặc hai hồ sơ nghi trùng không được tự động trở thành hai suất miễn giảm. Ngược lại, gộp hồ sơ có phê duyệt cũng không phải lý do xóa lịch sử dùng chương trình. Liên kết định danh được điều chỉnh có lưu vết, còn chứng từ cũ phải tiếp tục giải thích được.

## 2. Phân biệt giảm giá với thay đổi bên thanh toán

**Miễn/giảm giá** làm giảm số phải thu từ các bên theo chính sách mô phỏng. Miễn toàn bộ có thể được biểu diễn bằng mức giảm 100%, nhưng vẫn cần lý do, thẩm quyền và giới hạn. Giá ròng bằng không không có nghĩa là được xóa dòng dịch vụ hay bỏ nhật ký.

**Tài trợ hoặc chi trả thay** chuyển một phần nghĩa vụ sang một bên khác. Nếu đơn vị tài trợ trả 100.000 đồng thay người bệnh thì không được đồng thời ghi 100.000 đồng đó là giảm giá, trừ khi có hai nghiệp vụ độc lập được định nghĩa rõ. Nếu ghi cả hai cho cùng một khoản, hệ thống sẽ làm thiếu số phải thu.

**Điều chỉnh đơn giá** sửa hoặc thay phiên bản giá nguồn, khác với áp một chương trình giảm trên giá hợp lệ. Không dùng chương trình giảm để che lỗi chọn nhầm bảng giá.

Trong mô hình của bài:

```text
Giá gộp dòng = số lượng × đơn giá đã chọn
Giá ròng dòng = giá gộp dòng − miễn giảm được phân bổ cho dòng
Giá ròng chứng từ = tổng giá ròng các dòng
Giá ròng chứng từ = phần người bệnh chịu + phần các bên khác chịu
```

Các công thức trên chỉ mô tả mô hình mô phỏng, chưa bao gồm các cấu phần khác như thuế, phí hay quy tắc hợp đồng thực tế. Bài không giả định một khoản giảm luôn có thể áp lên phần bảo hiểm chịu hay phần người bệnh chịu. Hệ thống triển khai phải nêu rõ **cơ sở tính giảm** và **thứ tự phân chia trách nhiệm** theo quy định đã được xác minh của đơn vị.

## 3. Hồ sơ một chương trình phải đủ để tính lại

Chỉ lưu tên “ưu đãi tháng này” và một tỷ lệ là không đủ. Một phiên bản chương trình cần có ít nhất các nhóm thông tin sau:

| Nhóm | Dữ liệu cần làm rõ |
|---|---|
| Định danh và quản trị | Mã chương trình, mã phiên bản bất biến, trạng thái duyệt, người duyệt, lý do |
| Phạm vi | Cơ sở, kênh tiếp nhận, mã dịch vụ/nhóm giá, dòng bị loại trừ |
| Hiệu lực | Thời điểm bắt đầu/kết thúc, múi giờ, loại thời điểm dùng để xét |
| Điều kiện mô phỏng | Điều kiện đầu vào và bằng chứng được phép sử dụng; cách xử lý thiếu dữ liệu |
| Cơ sở tính | Giá niêm yết hay giá thỏa thuận, giá trước hay sau một bước giảm khác |
| Mức giảm | Tỷ lệ hoặc số tiền, đơn vị tiền, mức tối đa, giới hạn không âm |
| Kết hợp | Nhóm cộng dồn, cặp loại trừ, thứ tự tính, quy tắc chọn tổ hợp |
| Giới hạn | Theo dòng, chứng từ, lượt, chủ thể hay kỳ; cách đếm và trạng thái được tính |
| Vòng đời sử dụng | Giữ chỗ, xác nhận dùng, hết hạn giữ chỗ, hủy và hoàn lại quyền dùng |
| Làm tròn/phân bổ | Độ chính xác, quy tắc làm tròn, xử lý số dư và trường hợp đồng hạng |
| Sửa sau chốt | Điều kiện tính lại, phê duyệt điều chỉnh, cách liên kết bản cũ và bản thay thế |

### 3.1. Thời điểm xét phải có tên

Ví dụ một phiên bản quy định xét theo thời điểm chốt chứng từ, hiệu lực `[01/04/2030 00:00, 01/05/2030 00:00)` tại `Asia/Ho_Chi_Minh`. Dấu ngoặc có nghĩa là nhận thời điểm bắt đầu và không nhận thời điểm kết thúc. Lịch hẹn được tạo trong tháng 4 nhưng chứng từ chốt vào tháng 5 không đương nhiên thuộc chương trình này.

Nếu đơn vị muốn giữ ưu đãi theo thời điểm đặt lịch thì phải có quy tắc giữ ưu đãi riêng: giữ đến khi nào, thay lịch có mất quyền giữ không, hủy lịch giải phóng ra sao. Không được tự chọn mốc thời gian có lợi nhất trong từng giao dịch.

### 3.2. Phạm vi đếm không được bỏ trống

“Chỉ dùng một lần” cần được viết thành điều kiện kiểm thử được, chẳng hạn: một mã phiếu mô phỏng được xác nhận tối đa một lần trên một chứng từ đã chốt; bản xem thử không tiêu thụ lượt dùng. Quy tắc khác, như một lần trên mỗi người bệnh mỗi kỳ, đòi hỏi khóa chủ thể đã được đối soát và cách xử lý hồ sơ trùng.

Không lấy số lịch hẹn, số lượt khám hoặc số kết quả làm số lượt sử dụng nếu chính sách không quy định như vậy. Mỗi loại đối tượng có vòng đời khác nhau.

## 4. Ba loại giới hạn áp dụng đồng thời

### 4.1. Loại trừ tổ hợp

Hai chương trình có thể cùng đủ điều kiện nhưng không được đi chung. Ví dụ `NHOM_CHUOI` loại trừ `DAC_BIET`. Khi đó hệ thống tạo các phương án hợp lệ rồi chọn theo quy tắc đã công bố; không cộng cả hai vì từng chương trình đều qua kiểm tra điều kiện.

Quy tắc chọn có thể là giá ròng thấp nhất, ưu tiên chương trình theo hợp đồng hoặc lựa chọn đã được người có quyền xác nhận. Bài này dùng **tổng miễn giảm lớn nhất trên cùng tập dòng và cùng giá nguồn**. Đây không phải lời hứa rằng phần người bệnh chịu luôn thấp nhất trong mọi cơ chế phân chia trách nhiệm.

### 4.2. Thứ tự tính trong tổ hợp được phép

Giảm cố định rồi giảm phần trăm khác với giảm phần trăm rồi giảm cố định. Với giá gộp 1.000.000 đồng, giảm cố định 100.000 đồng rồi giảm 10% phần còn lại tạo tổng giảm 190.000 đồng. Giảm 10% trên giá gộp rồi trừ thêm 100.000 đồng tạo tổng giảm 200.000 đồng. Cả hai phép tính đều có thể đúng về số học nhưng chỉ một cách đúng với phiên bản chính sách đã chọn.

Cũng không cộng hai tỷ lệ tuần tự như 10% rồi 5% thành 15%. Nếu tỷ lệ thứ hai áp trên phần còn lại thì tổng giảm là `1 − 0,90 × 0,95 = 14,5%`, trước các giới hạn và làm tròn khác.

### 4.3. Trần tiền và hạn mức sử dụng

Cần phân biệt:

- **Trần mỗi dòng:** tổng giảm dòng không vượt giá gộp hoặc một mức thấp hơn do chính sách đặt ra.
- **Trần cả tổ hợp:** tổng giảm của các chương trình trong tổ hợp không vượt mức đã định.
- **Trần riêng chương trình:** chỉ khống chế phần giảm do chính chương trình đó tạo ra.
- **Hạn mức số lượt:** khống chế số quyết định đã xác nhận, không phải tổng tiền.
- **Ngân sách kỳ:** nếu có, khống chế tổng tiền theo phạm vi và kỳ xác định; phải nêu rõ khoản giữ chỗ có chiếm ngân sách không.

Khi có trần chung, cần quy định chương trình nào nhận phần hạn mức còn lại. Không được tùy ý cắt giảm của chương trình đầu hoặc chuyển số dư sang một dòng vốn bị loại trừ.

## 5. Bộ dữ liệu mô phỏng và chính sách được đóng băng

Chứng từ `CT-MG-007` thuộc lượt `LK-MG-007`, hồ sơ `HS-MG-007`. Các mã chỉ dùng cho học tập. Giả định dịch vụ đủ điều kiện về trạng thái để lập chứng từ, số lượng hợp lệ và giá đã được xác nhận; không diễn giải chuyên môn y khoa.

| Dòng | Mã dịch vụ giả lập | Số lượng | Đơn giá (đồng) | Giá gộp (đồng) | Được xét giảm |
|---|---|---:|---:|---:|---|
| L01 | DV-A | 1 | 1.000.000 | 1.000.000 | Có |
| L02 | DV-B | 2 | 300.000 | 600.000 | Có |
| L03 | DV-C | 1 | 400.000 | 400.000 | Không |
| **Tổng** | | | | **2.000.000** | **1.600.000 đủ điều kiện** |

Cùng một bộ giá nguồn được dùng để so sánh hai phương án:

| Phiên bản chương trình | Quy tắc mô phỏng |
|---|---|
| `CO_DINH@3` | Giảm 100.000 đồng trên tổng L01 và L02; phân bổ theo tỷ trọng giá gộp; thuộc `NHOM_CHUOI` |
| `TY_LE@5` | Giảm 10% trên giá L01 và L02 sau `CO_DINH@3`; cùng nhóm; tính sau mức cố định |
| `TRAN_CHUOI@2` | Tổng giảm của `NHOM_CHUOI` tối đa 220.000 đồng/chứng từ; mức cố định dùng trước, bước tỷ lệ chỉ nhận trần còn lại |
| `DAC_BIET@2` | Giảm 15% trên giá gộp L01 và L02, tối đa 200.000 đồng/chứng từ; loại trừ toàn bộ `NHOM_CHUOI` |

Giả định thêm:

1. Các phiên bản trên đã duyệt, đang có hiệu lực theo thời điểm chốt và phù hợp cơ sở mô phỏng.
2. `CO_DINH@3` dùng một mã phiếu còn lượt, chỉ được xác nhận một lần; chưa có quyết định khác giữ mã đó.
3. Không có thuế, phụ phí hoặc ưu đãi khác trong ca này. L03 không nhận miễn giảm ở bất kỳ bước nào.
4. Phân bổ theo giá trị đủ điều kiện; đơn vị tiền nhỏ nhất là một đồng. Nếu có số lẻ thì lấy phần nguyên, phân phần dư theo phần thập phân lớn nhất, hòa thì theo mã dòng tăng dần. Tổng sau phân bổ luôn bằng số tiền cần phân bổ.
5. Nếu hai tổ hợp có cùng tổng giảm, dùng thứ tự ưu tiên tổ hợp đã lưu trong phiên bản quy tắc, sau đó khóa định danh để kết quả không phụ thuộc thứ tự đọc dữ liệu.
6. Hủy sau chốt đảo đúng phân bổ gốc của phần bị hủy; không tự tính lại ưu đãi của các dòng còn lại. Đây là quy tắc mô phỏng riêng của ca, không phải cách xử lý bắt buộc ngoài thực tế.

## 6. Tính từng phương án và chọn tổ hợp

### 6.1. Phương án `NHOM_CHUOI`

**Bước 1: phân bổ giảm cố định.** Giá đủ điều kiện là 1.600.000 đồng:

```text
L01: 100.000 × 1.000.000 / 1.600.000 = 62.500
L02: 100.000 ×   600.000 / 1.600.000 = 37.500
```

**Bước 2: tính giảm tỷ lệ dự kiến trên phần còn lại.**

```text
L01 sau giảm cố định: 1.000.000 − 62.500 = 937.500
L02 sau giảm cố định:   600.000 − 37.500 = 562.500
Cơ sở tính tỷ lệ: 1.500.000
Giảm tỷ lệ dự kiến: 1.500.000 × 10% = 150.000
```

**Bước 3: áp trần chung.** Trần 220.000 đã dùng 100.000 ở bước đầu, nên chỉ còn 120.000 cho bước tỷ lệ. Không được áp đủ 150.000 rồi để tổng giảm thành 250.000.

Phân bổ 120.000 theo cơ sở sau giảm cố định:

```text
L01: 120.000 × 937.500 / 1.500.000 = 75.000
L02: 120.000 × 562.500 / 1.500.000 = 45.000
```

| Dòng | Giá gộp | Giảm cố định | Giảm tỷ lệ sau trần | Tổng giảm | Giá ròng |
|---|---:|---:|---:|---:|---:|
| L01 | 1.000.000 | 62.500 | 75.000 | 137.500 | 862.500 |
| L02 | 600.000 | 37.500 | 45.000 | 82.500 | 517.500 |
| L03 | 400.000 | 0 | 0 | 0 | 400.000 |
| **Tổng** | **2.000.000** | **100.000** | **120.000** | **220.000** | **1.780.000** |

### 6.2. Phương án `DAC_BIET`

Mức tính ban đầu là `1.600.000 × 15% = 240.000` đồng. Trần riêng làm mức được nhận còn 200.000 đồng. Phân bổ theo tỷ trọng giá gộp: L01 nhận 125.000; L02 nhận 75.000; L03 nhận 0. Giá ròng toàn chứng từ là 1.800.000 đồng.

### 6.3. Kết luận quyết định

`NHOM_CHUOI` được chọn vì tổng giảm 220.000 lớn hơn 200.000 trên cùng dữ kiện đầu vào. `DAC_BIET@2` được lưu trong vết đánh giá với lý do không chọn: tổ hợp loại trừ và có tổng giảm thấp hơn. Không ghi rằng chương trình này “không đủ điều kiện” nếu thực tế nó đủ điều kiện nhưng thua phương án khác.

Không chọn chỉ theo nhãn “15% lớn hơn 10%”. Mức cố định, cơ sở tính và trần làm kết quả khác với so sánh tỷ lệ đơn lẻ.

## 7. Tách miễn giảm khỏi phần từng bên chịu

Để minh họa đối chiếu, giả định một bộ phân chia trách nhiệm **hoàn toàn mô phỏng** được chốt sau miễn giảm, không mô tả quyền lợi bảo hiểm thực tế:

| Dòng | Giá ròng | Bên BH giả lập | Đơn vị tài trợ giả lập | Người bệnh giả lập |
|---|---:|---:|---:|---:|
| L01 | 862.500 | 500.000 | 200.000 | 162.500 |
| L02 | 517.500 | 280.000 | 200.000 | 37.500 |
| L03 | 400.000 | 0 | 0 | 400.000 |
| **Tổng** | **1.780.000** | **780.000** | **400.000** | **600.000** |

Các khoản của BH và đơn vị tài trợ vẫn nằm trong tổng phải thu 1.780.000 đồng. Chúng không phải 1.180.000 đồng giảm giá bổ sung. Miễn giảm của chứng từ chỉ là 220.000 đồng.

Cần lưu riêng ít nhất ba số theo từng bên: **phải chịu**, **đã thanh toán**, **còn phải thu hoặc phải hoàn**. Một bên đã được phân nghĩa vụ không có nghĩa là tiền đã về. Nếu mới người bệnh thanh toán 600.000 đồng, tiền thực nhận là 600.000, còn phải thu của hai bên kia là 1.180.000; không được báo đã thu đủ 1.780.000.

Một quyền lợi chưa xác nhận hoặc một yêu cầu thanh toán bị từ chối không được tự động biến thành giảm giá. Cách phân lại trách nhiệm, nếu cần, là một quyết định riêng có người duyệt và chứng từ điều chỉnh liên kết.

## 8. Luồng xem thử, chốt và ngăn áp dụng hai lần

```mermaid
flowchart TD
    A[Nhận tập dòng và phiên bản giá] --> B[Đọc các phiên bản chương trình hợp lệ]
    B --> C[Kiểm tra điều kiện và tạo tổ hợp được phép]
    C --> D[Tính theo thứ tự, trần và quy tắc làm tròn]
    D --> E[So sánh tổ hợp và xem thử]
    E --> F{Yêu cầu chốt?}
    F -->|Chưa| G[Không tiêu thụ mã phiếu]
    F -->|Có| H[Kiểm tra lại dữ kiện, quyền và lượt dùng]
    H --> I{Vẫn hợp lệ và giữ được tài nguyên?}
    I -->|Không| J[Trả lý do, tạo xem thử mới nếu cần]
    I -->|Có| K[Lưu quyết định, phân bổ và xác nhận lượt dùng cùng giao dịch]
    K --> L[Liên kết chứng từ và khoản phải thu từng bên]
```

Bản xem thử phải ghi rõ chưa chốt và thời điểm hết hiệu lực nếu có. Không hứa giữ mã phiếu chỉ vì màn hình từng hiển thị mức giảm. Nếu nghiệp vụ có giữ chỗ thì bản ghi giữ chỗ phải có khóa, hạn hết hạn và quy tắc giải phóng riêng.

Khi hai quầy cùng chốt một mã phiếu dùng một lần, thao tác “đọc còn lượt rồi ghi dùng” tách rời có thể cho cả hai vượt qua. Việc xác nhận lượt dùng và lưu quyết định phải có kiểm soát đồng thời trong cùng giao dịch nghiệp vụ. Chỉ một bên thành công; bên kia nhận lỗi xung đột cụ thể để xem lại, không âm thầm mất ưu đãi sau thu tiền.

Yêu cầu chốt có một khóa chống lặp gắn với ý định và phiên bản chứng từ. Gửi lại cùng yêu cầu phải trả lại cùng quyết định, không trừ thêm lượt dùng. Cùng khóa nhưng dữ kiện khác phải bị từ chối; sau một điều chỉnh hợp lệ phải dùng một ý định mới và liên kết quyết định trước.

Mã giả sau diễn đạt thứ tự nghiệp vụ, không phải triển khai một hệ thống thanh toán thật:

```text
snapshot = freeze(lines, price_versions, evaluation_time, allowed_evidence)
programs = eligible_versions(snapshot)
candidates = allowed_combinations(programs)
for combination in candidates:
    result = calculate_in_declared_order(combination, snapshot)
    result = apply_declared_caps_and_rounding(result)
    assert sum(line_discounts) == result.total_discount
    assert every_line_has_0_to_gross_discount
chosen = choose_by_versioned_selection_rule(candidates)
commit_once(chosen, snapshot, usage_reservation, idempotency_key)
```

Nếu không có tổ hợp hợp lệ, hệ thống có thể trả phương án không miễn giảm cùng lý do. Nếu thiếu dữ kiện bắt buộc hoặc phép tính lỗi thì phải báo trạng thái không thể quyết định, không giả vờ rằng người bệnh đã bị xác định là không đủ điều kiện.

## 9. Phiên bản quyết định và dấu vết giải thích

Chương trình đang có hiệu lực không được sửa âm thầm trên phiên bản đã tham chiếu. Thay mức giảm hoặc trần phải tạo phiên bản mới với hiệu lực, người duyệt và lý do riêng. Một chứng từ đã chốt tham chiếu phiên bản cũ vẫn phải tái hiện được số đã chốt.

Quyết định `QD-MG-007@1` nên giữ:

- Các mã dòng nguồn, số lượng, đơn giá, phiên bản giá, tập dòng được xét và bị loại.
- Mốc xét hiệu lực, múi giờ, cơ sở/kênh, điều kiện mô phỏng đã kiểm tra và tham chiếu bằng chứng tối thiểu.
- `CO_DINH@3`, `TY_LE@5`, `TRAN_CHUOI@2`, phiên bản quy tắc lựa chọn và làm tròn.
- Tổ hợp được chọn, phương án không chọn, lý do, cơ sở tính từng bước, mức dự kiến và mức bị giới hạn.
- Phân bổ theo từng chương trình và từng dòng; giá ròng; liên kết phiên bản phân chia trách nhiệm từng bên.
- Khóa chống lặp, mã lượt dùng/giữ chỗ, người thao tác, vai trò, thời điểm, người phê duyệt nếu cần.
- Trạng thái quyết định và liên kết đến bản đảo, bản điều chỉnh hoặc bản thay thế.

Không chỉ lưu `discount_total = 220000` rồi hy vọng suy ra mọi thứ từ bảng chương trình hiện tại. Dữ liệu cấu hình có thể đổi; các điều kiện nguồn cũng có thể thay đổi sau khi đối soát hồ sơ.

Ví dụ ngày hôm sau `TY_LE@6` giảm 8% thay cho 10% không làm thay đổi `QD-MG-007@1`. Yêu cầu tính lại cần nêu rõ dùng chính sách gốc hay chính sách mới theo thẩm quyền đã định, chênh lệch là bao nhiêu và ai chịu khoản đó. Việc sửa phiên bản kết quả của một dịch vụ chỉ cập nhật liên kết nghiệp vụ cần thiết; không tự cho phép nhân viên sửa giá hoặc tái cấp mã ưu đãi.

## 10. Hủy dịch vụ đã thu tiền: đảo phân bổ, không tính lại ngầm

Tiếp tục ca trên, giả định cả ba bên đã thực nộp đủ phần của mình: tổng nhận 1.780.000 đồng. Sau đó toàn bộ dòng L02, gồm hai đơn vị DV-B, được phê duyệt hủy theo quy trình mô phỏng. Quyết định hủy không do bài này suy ra từ tình trạng lâm sàng; đây là một dữ kiện đầu vào đã được người có quyền xác nhận.

Theo chính sách đóng băng của ca, đảo đúng L02:

```text
Giá gộp bị hủy                         600.000
Miễn giảm gốc cần đảo                  82.500
Giá ròng bị hủy / tổng phải hoàn      517.500
```

Số cần hoàn không phải 600.000 đồng vì phần 82.500 là miễn giảm, chưa từng được thu. Cũng không hoàn hết 517.500 cho người bệnh, vì số đó trước đây được nhiều bên thanh toán:

| Bên | Đã thu ban đầu | Phải hoàn do hủy L02 | Số giữ lại sau hoàn |
|---|---:|---:|---:|
| BH giả lập | 780.000 | 280.000 | 500.000 |
| Tài trợ giả lập | 400.000 | 200.000 | 200.000 |
| Người bệnh giả lập | 600.000 | 37.500 | 562.500 |
| **Tổng** | **1.780.000** | **517.500** | **1.262.500** |

Đối chiếu sau khi hoàn thành hoàn tiền:

```text
Giá gộp còn lại:       2.000.000 − 600.000 = 1.400.000
Giảm còn lại:            220.000 − 82.500 =   137.500
Giá ròng còn lại:      1.400.000 − 137.500 = 1.262.500
Tiền thực giữ:         1.780.000 − 517.500 = 1.262.500
```

Nếu vừa duyệt hủy nhưng chưa hoàn tiền, 517.500 đồng phải được thể hiện là khoản phải hoàn đang mở, không được báo là đã hoàn. Nếu một bên chưa thanh toán ban đầu, phần tương ứng thường cần đối trừ nghĩa vụ theo quy trình được duyệt thay vì tạo hoàn tiền từ khoản chưa thu; ca minh họa cố ý giả định đã thu đủ để tách rõ hai trường hợp.

Không chạy lại toàn bộ công thức trên L01 còn lại. Nếu làm vậy, L01 có thể nhận lại mức cố định 100.000 và thêm 90.000 tỷ lệ, thành giảm 190.000 thay vì 137.500 đã gắn với dòng gốc. Chênh lệch 52.500 đồng là một thay đổi mới, không phải kết quả tất yếu của việc hủy L02.

Trong ca này, hủy một phần không phục hồi mã phiếu và không sinh một khoản “trần còn dư” để dùng tiếp. Hoàn toàn bộ cũng không tự tái cấp mã; nếu đơn vị cho phép phục hồi thì cần một nghiệp vụ riêng có phê duyệt và chống phục hồi lặp. Lịch sử ghi nhận lần dùng gốc vẫn còn nguyên, cùng bản đảo liên kết.

Nếu chỉ hủy một trong hai đơn vị DV-B, phải xác định phần phân bổ theo đơn vị hoặc quy tắc tách dòng đã đóng băng, thay vì đảo toàn bộ L02. Trong dữ kiện chia đều này, mỗi đơn vị có giá ròng 258.750 đồng và giảm 41.250 đồng; hệ thống không được hoàn 300.000 đồng chỉ vì đó là đơn giá gộp.

## 11. Quyền truy cập và ngoại lệ cần bàn giao

| Vai trò mô phỏng | Được làm | Không được tự làm |
|---|---|---|
| Quản trị danh mục giá | Soạn phiên bản chương trình và ngày hiệu lực | Tự biến bản nháp thành chính sách đã duyệt nếu quy trình yêu cầu tách người duyệt |
| Người phê duyệt | Duyệt phiên bản, ngoại lệ trong hạn mức được giao | Sửa lùi dữ liệu chứng từ đã chốt không để lại bản điều chỉnh |
| Tiếp nhận/thu ngân | Xem chương trình phù hợp, xem thử và chốt trong quyền hạn | Sửa cấu hình chương trình, tự bỏ trần hay ép cộng dồn |
| Đối soát/kế toán | Đọc phân bổ, khoản phải thu/hoàn, lập nghiệp vụ điều chỉnh trong phạm vi | Đọc nội dung kết quả không cần thiết cho đối soát |
| Kiểm soát nội bộ | Xem vết quyết định và báo cáo được cấp quyền | Lấy dữ liệu ngoài phạm vi hoặc xóa dấu vết đã chốt |

Bằng chứng dùng xét chương trình chỉ thu thập ở mức cần thiết. Nhật ký nên tham chiếu chứng cứ có kiểm soát truy cập, không chép thông tin sức khỏe hoặc giấy tờ riêng tư vào thông báo lỗi và log kỹ thuật.

Các ngoại lệ cần có trạng thái và người tiếp nhận rõ ràng:

- **Hết hiệu lực giữa xem thử và chốt:** kiểm tra lại theo mốc xét của chính sách; nếu không có cơ chế giữ hợp lệ thì trả lý do và phương án mới, không dùng kết quả cũ một cách ngầm định.
- **Thiếu bằng chứng bắt buộc:** chuyển chờ bổ sung hoặc kiểm tra thủ công; không suy diễn từ nội dung kết quả hay tự xác nhận điều kiện.
- **Hồ sơ nghi trùng:** chặn hoặc chuyển duyệt nếu khóa sử dụng bị mâu thuẫn; không gộp người bệnh tự động để giải quyết xung đột ưu đãi.
- **Đặt trùng lịch:** xử lý lịch theo quy trình riêng; không tự xác nhận hai lượt dùng vì có hai bản ghi lịch.
- **Thêm dòng sau chốt:** tạo phiên bản chứng từ hoặc nghiệp vụ bổ sung theo chính sách; không thay tập dòng đầu vào của quyết định cũ.
- **Nhân viên yêu cầu vượt trần:** dùng luồng ngoại lệ có hạn mức phê duyệt và lý do; giữ nguyên kết quả tiêu chuẩn để đối chiếu, không sửa cấu hình chung cho một ca.
- **Chỉnh kết quả có lưu vết:** giữ chuỗi phiên bản kết quả và liên kết dòng dịch vụ; chỉ phát sinh điều chỉnh tài chính nếu có quyết định nghiệp vụ riêng được duyệt.

## Sản phẩm mẫu: Hồ sơ nghiệm thu quyết định miễn giảm đầu-cuối

Sản phẩm dưới đây nối dữ liệu và phép tính ở mục 5–10 thành một hồ sơ bàn giao có thể kiểm chứng. Đầu vào là `CT-MG-007` với ba dòng L01–L03, tổng giá gộp 2.000.000 đồng; L01 và L02 đủ điều kiện, L03 bị loại. Dùng đúng các phiên bản đã đóng băng ở mục 5, không có ưu đãi hoặc cấu phần giá bổ sung. Vai trò thu ngân được phép chốt trong hạn mức; quyết định hủy L02 sau đó do người có quyền phê duyệt.

### Hồ sơ đầu ra và trạng thái qua từng bước

| Bước | Bản ghi/đầu ra phải bàn giao | Điều kiện đối chiếu |
|---|---|---|
| 1. Xem thử | Hai phương án: `NHOM_CHUOI` giảm 220.000; `DAC_BIET@2` giảm 200.000 | Cùng giá nguồn và tập dòng đủ điều kiện; chưa xác nhận lượt dùng mã phiếu |
| 2. Chốt | `QD-MG-007@1`, tham chiếu `CT-MG-007`; chọn `CO_DINH@3` → `TY_LE@5` chịu `TRAN_CHUOI@2` | Lưu thời điểm chốt trong hiệu lực, vai trò được phép, khóa chống lặp, mã phiếu và phiên bản quy tắc; xác nhận đúng một lượt |
| 3. Lưu phân bổ | L01: giảm 137.500, ròng 862.500; L02: giảm 82.500, ròng 517.500; L03: giảm 0, ròng 400.000 | Tổng giảm 220.000; ròng 1.780.000; lý do không chọn `DAC_BIET@2` là tổng giảm thấp hơn trong nhóm loại trừ |
| 4. Phân trách nhiệm | BH giả lập 780.000; tài trợ giả lập 400.000; người bệnh giả lập 600.000; chi tiết dòng như mục 7 | Tổng trách nhiệm bằng ròng, không cộng 1.180.000 do hai bên kia chịu vào mức giảm |
| 5. Ghi nhận đã thu đủ | Từng bên có bản ghi nhận tiền mô phỏng đủ phần của mình, tổng 1.780.000 | Khoản còn phải thu bằng 0; chưa có hủy hoặc hoàn tiền |
| 6. Duyệt hủy L02 | Bản đảo `DAO-MG-007-L02@1` liên kết `QD-MG-007@1` và quyết định hủy; đảo gộp 600.000, giảm 82.500, ròng 517.500 | Mở phải hoàn BH 280.000, tài trợ 200.000, người bệnh 37.500; chưa giảm số tiền thực giữ khi chưa hoàn |
| 7. Xác nhận hoàn đủ | Các bản ghi hoàn mô phỏng liên kết bản đảo; tổng đã hoàn 517.500, phải hoàn còn 0 | Tiền giữ lại 1.262.500 bằng ròng L01 + L03; mã phiếu không tự phục hồi |

Đây là các bản ghi nghiệp vụ minh họa, không phải thông điệp FHIR hoàn chỉnh hay chỉ dẫn thực hiện thanh toán thật. Mỗi bước chốt, đảo và xác nhận hoàn phải lưu người thao tác, thời điểm, quyền được kiểm tra và tham chiếu nguồn; không đưa nội dung kết quả sức khỏe vào hồ sơ đối soát.

### Tiêu chí chấp nhận Given–When–Then

| Mã | Given — dữ kiện | When — sự kiện | Then — kết quả bắt buộc |
|---|---|---|---|
| AC01 | Dữ liệu và phiên bản hợp lệ như mục 5; mã phiếu chưa dùng | Thu ngân xem thử rồi chốt một lần thành công | Chọn `NHOM_CHUOI`, tổng giảm 220.000, ròng 1.780.000; chỉ chốt mới xác nhận một lượt dùng |
| AC02 | `QD-MG-007@1` đã lưu với khóa chốt gốc | Gửi lại cùng khóa và dữ kiện | Trả quyết định gốc, không tạo bản thứ hai hoặc tiêu thụ thêm lượt; cùng khóa nhưng dữ kiện khác bị từ chối |
| AC03 | Hai quầy có hai ý định chốt khác nhau cùng tranh mã phiếu một lần, cả hai đang trong hiệu lực | Cùng chốt | Chỉ một quầy thành công; quầy còn lại nhận xung đột, không ghi quyết định hoặc khoản thu mới từ kết quả xem thử cũ |
| AC04 | Đã thu đủ, hủy L02 đã được duyệt, chưa hoàn | Lập bản đảo | Mở phải hoàn 517.500 đúng ba bên; L01 giữ giảm 137.500; tiền thực giữ vẫn 1.780.000 cho tới khi có xác nhận hoàn |
| AC05 | Phải hoàn ở AC04 còn mở | Xác nhận hoàn đầy đủ, sau đó gửi lại cùng yêu cầu xác nhận | Lũy kế chỉ hoàn 517.500, còn giữ 1.262.500; không tạo hoàn hoặc phục hồi mã lặp |
| AC06 | Kết quả của DV-A được sửa bằng phiên bản mới có lưu vết, không có quyết định tài chính riêng | Cập nhật liên kết phiên bản kết quả | Giữ chuỗi kết quả cũ–mới và `QD-MG-007@1`; không tự tính lại giá hoặc cấp lại mã |

### Vì sao chọn thiết kế này?

1. **Đóng băng giá và chính sách:** cho phép kiểm toán tái hiện 220.000 ngay cả khi `TY_LE@6` được ban hành, thay vì lấy cấu hình hiện tại để sửa lịch sử.
2. **Phân bổ tới dòng và từng bên:** giải thích được 517.500 phải hoàn của L02 và nơi nhận từng phần; một tổng giảm ở đầu chứng từ không đủ xử lý hủy một đơn vị.
3. **Tách ý định chốt khỏi yêu cầu gửi lại:** khóa chống lặp giải quyết gửi lại một ý định, còn kiểm soát đồng thời bảo vệ mã một lần trước hai ý định khác nhau; cần cả hai để tránh xác nhận hai suất.
4. **Tách bản đảo khỏi xác nhận hoàn:** hủy có thể được duyệt trước khi hoàn xong. Hai trạng thái riêng giữ được khoản phải hoàn mở và không báo tiền đã rời quỹ khi chưa có xác nhận.

**Nhánh ngoại lệ:** Nếu mã phiếu bị quầy khác dùng sau bước xem thử, không chốt theo số xem thử và cũng không tự chuyển sang thu 1.800.000 của phương án khác. Trả xung đột, giữ nguyên lịch sử và yêu cầu xem thử/chấp thuận phương án mới theo quy trình. Nếu chỉ hủy một đơn vị DV-B thì ròng cần đảo là 258.750, giảm gốc là 41.250; dùng phân bổ từng bên của đúng đơn vị đã đóng băng hoặc chuyển rà soát nếu thiếu, không tự chia phần từng bên tùy ý.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Hai chương trình đủ điều kiện luôn được cộng | Bỏ qua loại trừ tổ hợp, cho mức giảm không được chính sách cho phép | Lưu ma trận kết hợp có phiên bản; chọn giữa 220.000 và 200.000, không cộng thành 420.000 |
| Lấy 10% trên giá gộp trong ca mẫu | Bỏ bước giảm cố định trước đó, làm sai cơ sở và phân bổ từng chương trình | Lưu cơ sở từng bước: 1.600.000 → trừ 100.000 → tính 10% trên 1.500.000 trước khi áp trần |
| Tổng giảm lên 250.000 | Chưa áp trần chung, vượt mức duyệt 30.000 | Kiểm tra trần toàn tổ hợp trước chốt; bước tỷ lệ chỉ nhận 120.000 thay vì 150.000 |
| Dòng L03 cũng nhận phân bổ | Dùng tổng chứng từ thay cho tập đủ điều kiện, giảm cả dịch vụ bị loại | Khóa tập L01–L02 và kiểm tra L03 luôn nhận 0; không dùng 2.000.000 làm mẫu số phân bổ ưu đãi |
| Báo người bệnh được giảm 1.400.000 | Gộp giảm 220.000 với 1.180.000 các bên khác chịu, làm mất nghĩa vụ phải thu | Trình bày riêng giảm giá 220.000, trách nhiệm BH/tài trợ 1.180.000 và phần người bệnh 600.000 |
| Hoàn 600.000 giá gộp L02 hoặc hoàn hết cho người bệnh | Nhầm giảm với tiền đã thu, gây hoàn thừa hoặc sai bên | Đảo ròng 517.500: BH 280.000, tài trợ 200.000, người bệnh 37.500 khi đã thu đủ; chưa hoàn thì ghi phải hoàn mở |
| Chứng từ cũ đổi theo chương trình mới | Chỉ đọc cấu hình hiện tại, không tái hiện được số đã chốt | Giữ phiên bản bất biến và snapshot tính toán; `TY_LE@6` không thay `QD-MG-007@1`; điều chỉnh phải có liên kết riêng |
| Quầy gửi lại làm mất hai lượt hoặc hai quầy cùng dùng một mã | Thiếu chống lặp hoặc xác nhận không nguyên tử, vượt hạn mức một lần | Cùng khóa/cùng dữ kiện trả quyết định gốc; hai khóa tranh mã chỉ một chốt thành công; không xác nhận lượt tách rời lưu quyết định |

## 12. Đối chiếu nghiệp vụ trước khi bàn giao

Với `CT-MG-007`, một lời giải thích đầy đủ phải tái hiện được chuỗi: 2.000.000 giá gộp → 1.600.000 thuộc phạm vi giảm → 100.000 cố định → 150.000 tỷ lệ dự kiến → giới hạn phần tỷ lệ còn 120.000 → 220.000 tổng giảm → 1.780.000 giá ròng. Sau đó mới giải thích 780.000, 400.000 và 600.000 là trách nhiệm ba bên chứ không phải ba ưu đãi mới.

Khi kiểm chứng một hệ thống dựa trên mô hình này, cần chứng minh ít nhất:

1. Cùng dữ liệu và phiên bản luôn cho cùng tổ hợp, phân bổ và lý do, kể cả khi thứ tự đọc chương trình thay đổi.
2. Mọi dòng có `0 ≤ giảm ≤ giá gộp`; tổng giảm dòng bằng tổng giảm quyết định; tổng giá ròng bằng tổng trách nhiệm các bên.
3. Mốc biên hiệu lực, tổng bằng đúng trần và tập dòng không có dịch vụ đủ điều kiện đều có kết quả xác định.
4. Xem thử không tiêu thụ lượt; gửi lại yêu cầu chốt không tạo lần dùng mới; hai quầy tranh một mã chỉ có một bên thành công.
5. Phiên bản chương trình mới không thay đổi chứng từ cũ; mọi tính lại hoặc ngoại lệ đều có liên kết và người có quyền duyệt.
6. Hủy L02 trong ca đã thu đủ tạo tổng phải hoàn 517.500 đồng, phân đúng từng bên; trước khi hoàn xong vẫn còn khoản phải hoàn mở.
7. Sau khi hoàn đủ, số còn lại 1.262.500 đồng khớp giữa giá ròng các dòng giữ lại và tiền thực giữ, không tái cấp mã hoặc phân bổ lại ưu đãi ngầm.

Điểm cốt lõi không phải “áp được bao nhiêu mã”, mà là mọi mức miễn giảm đều có phạm vi, thứ tự, giới hạn, phiên bản và dấu vết giải thích; phần từng bên chịu và dòng tiền được đối chiếu riêng từ đầu đến cuối.

## Bài thực hành

Các bài độc lập, không cộng tiền hoặc lượt dùng giữa các bài. Toàn bộ dữ liệu, điều kiện và bên chi trả đều giả lập; chỉ lập sản phẩm phân tích, không thực hiện giao dịch.

### Bài 1 — Chọn tổ hợp và tách nghĩa vụ khỏi đã thu

Chứng từ X có A = 600.000, B = 400.000, C = 200.000 đồng, mỗi dòng một đơn vị; chỉ A và B đủ điều kiện. Tổ hợp X1 giảm cố định 80.000 phân bổ theo giá gộp, sau đó giảm 10% phần còn lại; trần chung 160.000, phần cố định dùng trước, phần tỷ lệ sau trần phân bổ theo giá còn lại. Tổ hợp X2 giảm 15% giá gộp đủ điều kiện, trần 145.000, loại trừ X1. Chọn tổng giảm lớn nhất, không có cấu phần giá khác; mọi điều kiện và lượt dùng đều hợp lệ. Sau chốt, phân trách nhiệm BH 400.000, tài trợ 140.000, người bệnh 500.000; mới nhận tiền người bệnh.

**Đầu ra:** Bảng tính hai tổ hợp, phân bổ cố định/tỷ lệ của X1 tới từng dòng; kết luận tổ hợp chọn, giá ròng, tổng đã thu và còn phải thu từng bên. Nêu vì sao tài trợ không được trừ thêm vào ròng.

### Bài 2 — Phân bổ số dư và dòng bị loại

R01, R02, R03 có giá gộp bằng nhau là 100.001 đồng/dòng, đều đủ điều kiện. R04 giá gộp 9.000 đồng bị loại. Chỉ có giảm cố định 10.000 đồng trên tập đủ điều kiện, không có bước giảm khác. Lấy phần nguyên theo tỷ trọng giá gộp, phân từng đồng còn dư theo phần thập phân lớn nhất; hòa thì theo mã dòng tăng dần. Đơn vị nhỏ nhất một đồng, không có thuế/phí.

**Đầu ra:** Bảng giảm và ròng bốn dòng, cách xử lý phần dư, đối chiếu tổng giá gộp − tổng giảm = tổng ròng. Nêu một kiểm tra phát hiện nếu R04 nhận nhầm một đồng giảm.

### Bài 3 — Biên hiệu lực, tranh mã và gửi lại sau hết hạn

Chương trình Z xét theo thời điểm chốt, hiệu lực `[01/06/2030 00:00, 01/07/2030 00:00)` tại `Asia/Ho_Chi_Minh`. Mã `VN001` dùng một lần, không có giữ chỗ; hai quầy Q1/Q2 đã xem thử lúc 30/06 23:59:50 nhưng chưa dùng mã. Hai yêu cầu chốt với khóa K1/K2 khác nhau cùng đến lúc 23:59:59; giả sử Q1 thắng ghi. Q1 gửi lại K1 với dữ kiện giống hệt lúc 01/07 00:00:05. Tiếp đó có một yêu cầu dùng K1 nhưng đổi số lượng. Một yêu cầu mới khác dùng mã `VN002` chưa dùng, chốt đúng 01/07 00:00:00. Các điều kiện khác hợp lệ.

**Đầu ra:** Bảng kết quả cho năm yêu cầu: Q1 gốc, Q2 tranh mã, K1 gửi lại giống, K1 đổi dữ kiện và yêu cầu mới VN002. Nêu tổng lượt đã xác nhận trên từng mã và dữ liệu cần lưu để K1 gửi lại không bị tính như giao dịch mới.

### Bài 4 — Hủy khi có bên đã trả và bên chưa trả

Chứng từ Y đã chốt: D01 gộp 500.000, giảm 50.000, ròng 450.000, BH chịu 250.000 và người bệnh chịu 200.000; D02 gộp 300.000, giảm 30.000, ròng 270.000, BH chịu 150.000 và người bệnh chịu 120.000. BH mới trả đủ phần D01; người bệnh đã trả đủ cả hai dòng. D02 được phê duyệt hủy toàn bộ. Quy tắc đóng băng yêu cầu đảo phân bổ gốc, không tính lại D01, không phục hồi mã dùng một lần và không có điều chỉnh nào khác.

**Đầu ra:** Bảng trước hủy, sau duyệt hủy/chưa hoàn và sau hoàn đủ: nghĩa vụ còn lại, tiền thực giữ, phải thu, phải hoàn theo từng bên. Chỉ rõ số giảm cần đảo, số cần đối trừ nghĩa vụ, số phải hoàn thực tế và các liên kết/lượt dùng phải giữ.

## Câu hỏi tự kiểm tra

1. Một chương trình đủ điều kiện nhưng không được chọn vì tổ hợp khác giảm nhiều hơn có nên bị ghi là “không đủ điều kiện” không? Vì sao?
2. Vì sao thay lịch hẹn hoặc duyệt gộp hồ sơ trùng không tự tạo một lượt dùng ưu đãi mới?
3. Thiếu bằng chứng bắt buộc khác gì với có đủ bằng chứng nhưng không đạt điều kiện? Màn hình nên phân biệt thế nào?
4. Tại sao có trần tổng bằng nhau vẫn phải lưu cơ sở và phân bổ của từng bước giảm?
5. Một bên được phân nghĩa vụ thanh toán nhưng chưa trả có làm tăng tiền thực nhận không? Hủy phần này có luôn tạo hoàn tiền không?
6. Khi giá ròng bằng 0 hoặc kết quả dịch vụ được sửa phiên bản, những dấu vết nào vẫn phải giữ và điều gì không được tự động suy ra?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

X1: cơ sở đủ điều kiện 1.000.000; giảm cố định 80.000, còn 920.000. Bước tỷ lệ dự kiến 92.000, nhưng trần còn 80.000 nên tổng giảm chỉ 160.000. X2: 15% × 1.000.000 = 150.000, bị giới hạn còn 145.000. Chọn X1 vì giảm nhiều hơn 15.000 trên cùng giá nguồn.

| Tổ hợp | Tổng giảm sau trần | Ròng toàn chứng từ | Quyết định |
|---|---:|---:|---|
| X1 | 160.000 | 1.040.000 | Chọn |
| X2 | 145.000 | 1.055.000 | Đủ điều kiện nhưng giảm thấp hơn |

| Dòng | Gộp | Giảm cố định | Giảm tỷ lệ sau trần | Ròng |
|---|---:|---:|---:|---:|
| A | 600.000 | 48.000 | 48.000 | 504.000 |
| B | 400.000 | 32.000 | 32.000 | 336.000 |
| C | 200.000 | 0 | 0 | 200.000 |
| **Tổng** | **1.200.000** | **80.000** | **80.000** | **1.040.000** |

Tỷ trọng A:B sau giảm cố định vẫn là 60:40 nên phần tỷ lệ 80.000 chia thành 48.000 và 32.000. Ròng khớp trách nhiệm 400.000 + 140.000 + 500.000 = 1.040.000. Đã thu người bệnh 500.000; phải thu BH 400.000, tài trợ 140.000, người bệnh 0, tổng còn phải thu 540.000. Tài trợ là bên chịu 140.000 trong giá ròng, không phải giảm thêm 140.000 khỏi giá ròng.

### Bài 2

Mỗi dòng đủ điều kiện nhận phần tính toán 10.000/3; lấy phần nguyên 3.333 mỗi dòng còn dư một đồng. Phần lẻ bằng nhau nên R01 nhận đồng dư theo thứ tự mã.

| Dòng | Gộp | Giảm | Ròng |
|---|---:|---:|---:|
| R01 | 100.001 | 3.334 | 96.667 |
| R02 | 100.001 | 3.333 | 96.668 |
| R03 | 100.001 | 3.333 | 96.668 |
| R04 | 9.000 | 0 | 9.000 |
| **Tổng** | **309.003** | **10.000** | **299.003** |

Kiểm tra `giảm(R04) = 0` độc lập với kiểm tra tổng: dù tổng giảm vẫn là 10.000, phân một đồng sang R04 cũng sai phạm vi. Cần đồng thời kiểm tra tổng và tập dòng, không chỉ sự cân bằng tiền.

### Bài 3

| Yêu cầu | Kết quả | Lý do và tác động lượt dùng |
|---|---|---|
| Q1 gốc/K1 | Chốt thành công | Trong hiệu lực, thắng xác nhận VN001; dùng một lượt |
| Q2/K2 | Xung đột mã đã được xác nhận | Xem thử không giữ mã; không lưu quyết định thành công, không tăng lượt |
| K1 gửi lại giống sau hết hạn | Trả quyết định thành công gốc | Đây là phát lại cùng ý định đã chốt, không xét thành một lần áp dụng mới hoặc trừ thêm lượt |
| K1 đổi dữ kiện | Từ chối khóa dùng với dữ kiện khác | Không sửa quyết định gốc; không tăng lượt |
| Yêu cầu mới/VN002 tại mốc kết thúc | Không áp dụng Z vì hết hiệu lực | Mốc kết thúc bị loại; không tiêu thụ VN002, trả lý do/phương án xem thử mới nếu cần |

Tổng VN001 đã xác nhận một lượt; VN002 bằng 0. Lưu phạm vi khóa K1, dấu nhận diện dữ kiện đầu vào, định danh/phiên bản chứng từ, kết quả và quyết định gốc, liên kết lượt dùng, người thao tác, quyền và mốc chốt. Tra cứu cùng ý định trước khi coi yêu cầu gửi lại là một chốt mới, nhưng vẫn kiểm tra quyền truy cập khi trả kết quả. Chống lặp không thay thế kiểm soát đồng thời giữa K1 và K2.

### Bài 4

Trước hủy: ròng 720.000, BH chịu 400.000, người bệnh 320.000. Đã thu BH 250.000 và người bệnh 320.000, tổng 570.000; chỉ BH còn nợ 150.000. Đảo D02: gộp 300.000, giảm gốc 30.000, ròng 270.000. Trong đó BH chưa trả 150.000 nên giảm nghĩa vụ/phải thu 150.000, không hoàn tiền từ khoản chưa thu; người bệnh đã trả 120.000 nên mở phải hoàn 120.000.

| Mốc | Bên | Nghĩa vụ còn lại | Tiền thực giữ từ bên đó | Còn phải thu | Còn phải hoàn |
|---|---|---:|---:|---:|---:|
| Trước hủy | BH | 400.000 | 250.000 | 150.000 | 0 |
| Trước hủy | Người bệnh | 320.000 | 320.000 | 0 | 0 |
| Sau duyệt hủy/chưa hoàn | BH | 250.000 | 250.000 | 0 | 0 |
| Sau duyệt hủy/chưa hoàn | Người bệnh | 200.000 | 320.000 | 0 | 120.000 |
| Sau hoàn đủ | BH | 250.000 | 250.000 | 0 | 0 |
| Sau hoàn đủ | Người bệnh | 200.000 | 200.000 | 0 | 0 |

Sau hủy, ròng còn 450.000 = 500.000 − 50.000; trước hoàn, tiền giữ 570.000 = ròng 450.000 + phải hoàn 120.000. Sau hoàn tiền giữ 450.000, khớp D01. Giữ quyết định miễn giảm gốc, phân bổ từng dòng/bên, phê duyệt hủy, bản đảo, đối trừ nghĩa vụ BH và xác nhận hoàn người bệnh với khóa chống lặp riêng. Không tính lại giảm D01 và không xóa/phục hồi lượt mã đã dùng, vì quy tắc đóng băng không cho phép.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** Đủ điều kiện là đánh giá đầu vào; không chọn là quyết định giữa các tổ hợp hợp lệ. Lưu cả trạng thái đủ điều kiện và lý do thua phương án khác giúp giải thích và khiếu soát đúng nguyên nhân.
2. Lịch hẹn, định danh hồ sơ và lượt dùng có vòng đời riêng. Thay lịch không xác nhận dịch vụ mới; gộp hồ sơ có phê duyệt phải giữ liên kết và lịch sử sử dụng, nếu không sẽ lách giới hạn bằng bản ghi trùng.
3. Thiếu bằng chứng là **chưa thể quyết định/chờ bổ sung**, còn đủ bằng chứng nhưng không đạt là **không đủ điều kiện với lý do cụ thể**. Tách trạng thái giúp nhân viên biết cần bổ sung hay xem phương án khác, tránh tự suy diễn thông tin sức khỏe.
4. Hai cách tính có thể cùng chạm trần nhưng chia phần giảm giữa chương trình hoặc dòng khác nhau. Khi hủy một dòng hoặc truy vết ngân sách, chỉ tổng giảm không cho biết phải đảo phần nào; cần cơ sở và phân bổ gốc.
5. **Không tăng tiền thực nhận.** Nghĩa vụ chưa trả vẫn là phải thu; khi hủy có thể cần giảm/đối trừ phải thu theo quyết định được duyệt, không hoàn tiền chưa nhận. Nếu đã trả một phần thì tách phần đã thu và phần còn nợ.
6. Giá ròng 0 vẫn giữ dòng nguồn, lý do giảm, phiên bản chính sách, thẩm quyền và nhật ký. Sửa kết quả giữ chuỗi phiên bản cũ–mới và liên kết dịch vụ; không tự suy ra được sửa giá, hoàn tiền hoặc cấp lại ưu đãi. Các quyết định tài chính phải có căn cứ và phê duyệt riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Tách được hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả và quyết định miễn giảm; không dùng số bản ghi trùng để tăng lượt ưu đãi.
- [ ] Chỉ rõ tập dòng đủ điều kiện/bị loại; dòng bị loại nhận giảm bằng 0 trong mọi bước và mọi lần phân số dư.
- [ ] Mọi chương trình có phiên bản duyệt, mốc xét hiệu lực, múi giờ và kết quả kiểm tra tại đúng hai biên thời gian.
- [ ] Ma trận cộng dồn/loại trừ, thứ tự, trần và quy tắc chọn khi hòa đều cho kết quả xác định trên cùng dữ kiện.
- [ ] Tính đúng cơ sở từng bước; tổng giảm dòng bằng tổng giảm quyết định và mỗi dòng thỏa `0 ≤ giảm ≤ giá gộp`.
- [ ] Phân bổ phần dư theo quy tắc đã đóng băng, tổng không lệch dù đổi thứ tự đọc dòng.
- [ ] Tổng ròng bằng tổng trách nhiệm các bên; sổ đối chiếu tách phải chịu, đã thu, còn phải thu và phải hoàn.
- [ ] Xem thử không dùng lượt; cùng khóa/cùng dữ kiện trả bản gốc; khác dữ kiện bị từ chối; hai quầy tranh một mã chỉ một chốt thành công.
- [ ] Chứng từ cũ tái hiện được từ snapshot; phiên bản chương trình hoặc kết quả mới không tự sửa quyết định tài chính đã chốt.
- [ ] Hủy toàn bộ/một phần đảo đúng phân bổ gốc; chỉ hoàn phần đã nhận đúng bên và không báo đã hoàn khi còn nghĩa vụ hoàn mở.
- [ ] Chỉ vai trò được giao mới duyệt/chốt/điều chỉnh; dấu vết giữ nguồn, người, thời điểm và liên kết, không sao chép thông tin sức khỏe không cần thiết.
- [ ] Tất cả ca và số tiền được ghi rõ là giả lập; tài liệu không đưa điều kiện quyền lợi thật, kết luận pháp lý hoặc hướng dẫn chẩn đoán/điều trị.

## Tài liệu tham khảo

Các nguồn dưới đây dùng đối chiếu mô hình thông tin nghiệp vụ, không quy định các mức miễn giảm, trần, thứ tự, cách hoàn hoặc điều kiện hưởng quyền lợi của bài. Toàn bộ quy tắc tính và dữ liệu bài tập là thiết kế mô phỏng; bài không tuyên bố một ánh xạ triển khai FHIR hoàn chỉnh.

1. [HL7 FHIR R4 — ChargeItemDefinition](https://hl7.org/fhir/R4/chargeitemdefinition.html): Tra cứu định nghĩa điều kiện áp dụng và thành phần giá của mã tính phí, cùng phiên bản quy tắc; tài nguyên cần được đặc tả thêm theo bối cảnh, không cung cấp sẵn thuật toán cộng dồn của ca mẫu.
2. [HL7 FHIR R4 — Invoice](https://hl7.org/fhir/R4/invoice.html): Tra cứu liên kết dòng tính phí, thành phần giá ở dòng/tổng và tổng tiền trên chứng từ; dùng để đối chiếu việc giải thích giá nguồn và khoản giảm.
3. [HL7 FHIR R4 — Account](https://hl7.org/fhir/R4/account.html): Tra cứu ngữ cảnh tài khoản thu phí và các bên có trách nhiệm thanh toán. Phép tính số dư và phân bổ trách nhiệm thuộc hệ thống nghiệp vụ, không phải một bộ quy tắc bảo hiểm được đặc tả sẵn trong tài nguyên.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu tác nhân, hoạt động, nguồn và phiên bản đích khi tạo/sửa bản ghi; hỗ trợ thiết kế truy nguyên quyết định và bản điều chỉnh, không thay thế quy trình phê duyệt nội bộ.
