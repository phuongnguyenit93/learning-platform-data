# Nghiệm thu gộp hồ sơ trùng với liên kết và công nợ được bảo toàn

> **Trọng tâm:** Nghiệm thu là đưa ra quyết định **đạt, không đạt hoặc chưa đủ bằng chứng** theo tiêu chí đã thống nhất. Cùng một đối tượng theo bằng chứng học tập không có nghĩa là được phép xóa nguồn, đổi chủ nghĩa vụ, cộng hai lần hoặc mở rộng quyền xem.

## Mục tiêu học tập

- Phân biệt bằng chứng cùng danh tính trong lớp với phê duyệt cho phép gộp một phạm vi cụ thể.
- Đối chiếu hai đường nguồn **NB01 → LK7 → K1** và **NB02 → LK2 → K0** theo cả hai chiều trước, sau và khi kiểm tra tách lại.
- Chứng minh nghĩa vụ duy nhất **100000 điểm mô phỏng lớp học không quy đổi**, đã tồn tại từ một năm trước, vẫn nằm đúng trên LK2 và chỉ được tính một lần.
- Kết luận không đạt khi thiếu phê duyệt/phạm vi, đổi nguồn, tính trùng, mất lịch sử hoặc mở rộng quyền.

## 1. Bối cảnh và ranh giới của bài

Trong phân tích nghiệp vụ vận hành cơ sở y tế, việc một biểu diễn hồ sơ trông gọn hơn không đủ để kết luận rằng tình huống gộp hồ sơ trùng đã đạt nghiệm thu. Người nghiệm thu phải chứng minh được rằng quyết định đúng đối tượng, đúng thẩm quyền và không làm mất nguồn gốc liên kết, nghĩa vụ hoặc lịch sử của từng hồ sơ ban đầu.

Bài này thuộc chương **Nghiệm thu liên thông** của **BUSINESS_DOMAIN_HEALTHCARE**, phục vụ **Phân tích nghiệp vụ vận hành cơ sở y tế**. Các khái niệm BA nền tảng được học ở phần khác; ở đây chỉ vận dụng chúng vào biên bản nghiệm thu nghiệp vụ.

Toàn bộ tình huống là **diễn tập trên giấy**. NB01, NB02, NB03, LK7, LK2, K1, K0, GT0 và GT1 là mã hư cấu. Không có hồ sơ người thật, dữ liệu liên hệ thật, thao tác nhận dạng thật hoặc hệ thống gộp hồ sơ thật. Không thực hiện giao dịch, thu hồi nghĩa vụ, thanh toán hay bù trừ tài chính. Bài không hướng dẫn chẩn đoán, điều trị, thuốc, xét nghiệm, bệnh phẩm, triển khai kỹ thuật hoặc kiểm thử an ninh.

## 2. Bộ dữ kiện nghiệm thu cố định

### 2.1. Ba hồ sơ, hai đường nguồn và một nghĩa vụ

| Thành phần | Dữ kiện dùng trong bài | Điều phải được giữ nguyên |
|---|---|---|
| NB01 | Có nhãn hiển thị và nhãn liên hệ giả lập riêng | Đường nguồn NB01 → LK7 → K1 |
| NB02 | Nhãn liên hệ khác NB01; giảng viên kiểm chứng độc lập rằng NB01 và NB02 đại diện cùng danh tính trong tình huống lớp học | Đường nguồn NB02 → LK2 → K0 |
| NB03 | Cùng nhãn hiển thị và nhãn liên hệ với NB01, nhưng giảng viên xác nhận đây là danh tính khác | Không đưa NB03 vào phạm vi gộp NB01/NB02 |
| GT0 → GT1 | Chuỗi nhãn của bằng chứng cùng danh tính, được coi là bằng chứng đóng kín do giảng viên xác minh | Giữ lịch sử GT0, bản kế tiếp GT1 và quan hệ giữa chúng |
| LK2 | Mang toàn bộ nghĩa vụ đã có từ một năm trước | Đúng **100000 điểm mô phỏng lớp học không quy đổi**, một nghĩa vụ, không thay đổi giá trị |
| LK7 | Là nhánh nguồn của NB01 | Không chuyển nghĩa vụ của LK2 sang đây, không bù trừ vào đây |
| K1, K0 | Hai mã đích nguồn đã cho | Không diễn giải thêm ý nghĩa, không hoán đổi chúng |

K1 và K0 chỉ là mã trong phiếu lớp học, không phải kết luận về tình trạng lâm sàng hay trạng thái thu tiền. LK7 và LK2 cũng không được mặc định có thể thay thế cho nhau chỉ vì hai hồ sơ được xác minh cùng danh tính.

Số **100000** là giá trị cố định, không có đơn vị tiền tệ, không quy đổi ra tiền, không phát sinh lãi, phí hoặc nghĩa vụ bổ sung. Mốc “từ một năm trước” là thuộc tính lịch sử phải bảo toàn, không phải căn cứ để tính thêm. Bài không cung cấp và không cần ngày sinh, số định danh, địa chỉ hoặc thông tin liên hệ thực.

### 2.2. Điều bằng chứng cho biết và điều nó không cho biết

Bằng chứng GT0 → GT1 được dùng như một kết quả kiểm chứng đóng kín: người học chỉ đối chiếu mã phiên bản và xác nhận của giảng viên, **không học cách suy đoán danh tính** từ tên, liên hệ hoặc thuộc tính cá nhân.

Hai nhận định phải cùng đúng:

1. **NB01 và NB02:** khác nhãn liên hệ không phủ định kết quả kiểm chứng độc lập rằng hai mã cùng danh tính trong tình huống.
2. **NB01 và NB03:** giống nhãn hiển thị/liên hệ không cho phép kết luận cùng danh tính; dữ kiện giảng viên xác định chúng khác nhau.

GT1 không phải giấy phép gộp. Chuỗi GT0 → GT1 cho biết diễn biến của bằng chứng, không có nghĩa NB01 biến thành NB02 hoặc LK2 biến thành LK7. Không tự bổ sung nội dung vào bằng chứng đóng kín và không thay thế bằng một quy tắc so khớp tự động.

### 2.3. Phê duyệt là một điều kiện riêng

Để một bản chạy có thể được xét đạt, hồ sơ diễn tập phải có **phiếu phê duyệt giả lập đã ký**, khác với phiếu bằng chứng cùng danh tính. Phiếu phải chỉ rõ:

- Đối tượng được xem xét là NB01 và NB02; NB03 nằm ngoài phạm vi.
- Phạm vi chỉ là biểu diễn gộp phục vụ đối chiếu trên giấy, không xóa hoặc viết lại hai nguồn.
- Hai đường nguồn và toàn bộ nghĩa vụ trên LK2 phải được giữ nguyên.
- Vai trò và phạm vi truy cập giữ theo từng nguồn; không hợp nhất các quyền thành một quyền rộng hơn.
- Có yêu cầu kiểm tra lịch sử và tách lại trên giấy trước khi kết luận cuối cùng.

Đây là **điều kiện của ca đạt**, không phải lời khẳng định rằng phiếu đã tồn tại. Khi nhận một bộ bằng chứng cụ thể, nếu thiếu chữ ký giả lập, không rõ phạm vi hoặc không xác định được vai trò phê duyệt hợp lệ trong lớp, phải dừng quyết định đạt. Không tự điền hộ nội dung còn thiếu.

## 3. Các bất biến cần nghiệm thu

“Bất biến” trong bài là dữ kiện phải không đổi qua các bản đối chiếu, dù cách trình bày chung đã thay đổi.

### 3.1. Bảo toàn nguồn và nội dung

Sau biểu diễn gộp, vẫn phải đọc được đầy đủ hai dòng:

```text
Nguồn thứ nhất: NB01 → LK7 → K1
Nguồn thứ hai: NB02 → LK2 → K0
Nghĩa vụ duy nhất: trên LK2, 100000 điểm mô phỏng lớp học không quy đổi,
                  có lịch sử từ một năm trước.
NB03: ngoài phạm vi, không tham gia biểu diễn gộp.
```

Không chấp nhận “giữ đủ số lượng mã” nếu chúng bị nối sai. Bản có NB01, NB02, LK7, LK2, K1, K0 nhưng nối NB01 → LK2 hoặc LK7 → K0 vẫn không đạt. Tính đúng của **quan hệ** quan trọng ngang với sự có mặt của từng mã.

Nội dung và vai trò gốc phải được giữ theo bản nguồn được giảng viên chốt. Bài không gán thêm nội dung ẩn cho các mã. Nếu phiếu lớp học thực tế không có bản nguồn đủ để đối chiếu nội dung hoặc vai trò, kết luận là **chưa đủ bằng chứng**, không suy đoán “không thay đổi”.

### 3.2. Bảo toàn nghĩa vụ, không cộng trùng và không chuyển nhánh

Một nghĩa vụ có thể được nhắc đến tại nhiều vị trí trong tập phiếu: dòng nguồn LK2, trang tổng quan và trang tách lại. Đó vẫn là **một nghĩa vụ**, không phải ba nghĩa vụ khác nhau.

| Thời điểm đối chiếu trên giấy | Nơi quy thuộc nghĩa vụ | Giá trị được tính một lần | Yêu cầu |
|---|---|---:|---|
| Trước gộp | LK2 của NB02 | 100000 điểm | Có thuộc tính lịch sử từ một năm trước |
| Sau biểu diễn gộp | Vẫn LK2 của NB02 | 100000 điểm | Trang chung chỉ tham chiếu, không tạo thêm nghĩa vụ |
| Sau kiểm tra tách lại | Trả đúng nhánh NB02 → LK2 → K0 | 100000 điểm | Không để lại bản tính trùng ở trang chung hoặc LK7 |

Quy tắc tổng hợp cho nghĩa vụ được giao trong bài:

```text
Trước gộp = Sau gộp = Sau kiểm tra tách lại
          = 100000 điểm mô phỏng lớp học không quy đổi, tính một lần.
```

Đây là đối chiếu trên cùng một nghĩa vụ qua ba thời điểm, **không cộng** ba cột thành 300000. Cũng không đặt thêm một dòng 100000 có thể cộng vào tổng chỉ vì trang chung cần hiển thị nghĩa vụ.

Không đạt trong mọi trường hợp sau:

- Tổng trở thành 200000 vì cùng một nghĩa vụ xuất hiện ở nguồn và ở trang chung.
- Tổng vẫn 100000 nhưng nghĩa vụ đã được chuyển từ LK2 sang LK7.
- Tổng bị giảm về 0 bằng một dòng bù trừ vào LK7.
- Số vẫn đúng nhưng mất dấu “từ một năm trước”, mất nguồn NB02 hoặc bị ghi như một nghĩa vụ mới.

Do đó kiểm tra số tổng chỉ là một phần. Phải kiểm tra đồng thời **giá trị, nguồn, tính duy nhất và lịch sử**.

### 3.3. Bảo toàn quyền theo nguồn

Bảng vai trò nguồn do giảng viên chốt là mốc đối chiếu. Trong biểu diễn gộp, người chỉ được xem nội dung của một nhánh không mặc nhiên có quyền xem nhánh còn lại. Hai hồ sơ cùng danh tính không phải lý do mở rộng phạm vi công việc của người tham gia.

Nghiệm thu trên giấy bằng cách so phạm vi ghi trên phiếu trước và sau, không thử truy cập tài khoản hay hệ thống. Nếu trang chung tiết lộ nội dung của nhánh nằm ngoài phạm vi người đọc theo bảng nguồn, bản chạy không đạt dù đường liên kết và điểm nghĩa vụ đều đúng.

## 4. Vai trò và trách nhiệm nghiệm thu

| Vai trò trong lớp | Trách nhiệm | Không được dùng để thay thế |
|---|---|---|
| Giảng viên xác minh bằng chứng | Xác nhận độc lập kết quả cùng/khác danh tính và lịch sử GT0 → GT1 | Không biến nhãn liên hệ thành quy tắc nhận dạng |
| Người phê duyệt được chỉ định | Ký phiếu giả lập, chốt đối tượng và giới hạn được phép | Không dùng riêng GT1 làm phê duyệt |
| Người trình bày bản gộp trên giấy | Trình bày trang chung cùng hai nhánh nguồn, không sửa nội dung/vai trò nguồn | Không tự duyệt sản phẩm của mình bằng một tuyên bố chung chung |
| Người nghiệm thu | Đối chiếu bằng chứng, phê duyệt, các bất biến và kiểm tra tách lại | Không sửa hộ lỗi rồi ghi nhận bản lỗi là đạt |
| Người ghi biên bản | Ghi kết quả từng tiêu chí, bản được xem xét và các thiếu sót | Không xóa dấu vết của một lần không đạt trước đó |

Các trách nhiệm này là vai trò của bài tập, không phải phân quyền hệ thống thực tế. Chữ ký phê duyệt và xác nhận bằng chứng phải là hai mục kiểm soát tách biệt, kể cả khi một cách tổ chức lớp cho phép một người đảm nhận nhiều vai trò. Người nghiệm thu vẫn phải thấy rõ họ đang đối chiếu bằng chứng nào và quyết định cho phép nào.

## 5. Quy trình ra quyết định nghiệm thu trên giấy

```mermaid
flowchart TD
    A["Nhận bộ phiếu và bản nguồn đã chốt"] --> B{"Đủ bằng chứng cùng danh tính và lịch sử?"}
    B -- Không --> X["Chưa đủ bằng chứng - không chấp nhận"]
    B -- Có --> C{"Phê duyệt đã ký và phạm vi rõ?"}
    C -- Không --> Y["Không đạt điều kiện phê duyệt"]
    C -- Có --> D["Đối chiếu hai đường nguồn và nghĩa vụ trên LK2"]
    D --> E{"Đúng nguồn, đúng điểm, không trùng?"}
    E -- Không --> Z["Không đạt - ghi sai lệch"]
    E -- Có --> F["Đối chiếu lịch sử, vai trò và truy nguyên hai chiều"]
    F --> G["Kiểm tra tách lại trên giấy"]
    G --> H{"Cả hai nguồn còn nguyên và không mở rộng quyền?"}
    H -- Không --> Z
    H -- Có --> I["Đạt trong đúng phạm vi đã phê duyệt"]
```

### Bước 1. Chốt đối tượng và bản được nghiệm thu

Ghi rõ đang xét biểu diễn gộp NB01/NB02, không xét NB03. Xác định bản nguồn nào và bản biểu diễn nào đang được xem. Không lấy phiếu trước gộp của một lần chạy và phiếu sau gộp của lần khác để ghép thành kết luận đạt.

Đây là sử dụng bộ phiếu để nghiệm thu, không phải thiết kế bộ dữ liệu mới. Nếu bằng chứng cần thiết bị thiếu, yêu cầu bổ sung đúng phần đó qua giảng viên; không tự làm lại dữ kiện cho dễ đạt.

### Bước 2. Qua hai cửa kiểm soát riêng

- **Cửa bằng chứng:** xác nhận của giảng viên cho NB01/NB02, sự khác biệt của NB03 và lịch sử GT0 → GT1 đều có mặt.
- **Cửa phê duyệt:** phiếu giả lập đã ký, rõ phạm vi NB01/NB02, rõ yêu cầu giữ nguồn, nghĩa vụ, vai trò và tách lại.

Không có cửa nào được miễn vì kết quả sau gộp “nhìn có vẻ đúng”. Thiếu phê duyệt hoặc thiếu phạm vi là lý do không chấp nhận bản chạy ngay cả khi các con số khớp.

### Bước 3. Đi theo từng đường nguồn

Đọc từ NB01 qua LK7 tới K1, rồi đọc từ NB02 qua LK2 tới K0. Với mỗi đường, so nội dung và vai trò nguồn trước/sau. Chỉ đánh dấu đạt khi chuỗi không bị đứt, đổi nhánh hoặc thay đích.

Không chọn một hồ sơ làm “nguồn thắng” rồi coi hồ sơ kia mất vai trò nguồn. Trang chung là cách trình bày để đối chiếu, không phải giấy phép xóa lịch sử NB02 hoặc đổi LK2 thành LK7.

### Bước 4. Đối chiếu nghĩa vụ bằng hai câu hỏi

1. Nghĩa vụ 100000 điểm còn đúng trên LK2, có nguồn NB02 và lịch sử từ một năm trước không?
2. Trong phép tổng hợp của bài, cùng nghĩa vụ đó có được tính đúng một lần, không chuyển hoặc bù trừ vào LK7 không?

Chỉ “có” ở câu đầu mà “không” ở câu sau vẫn không đạt. Ngược lại, tổng đúng nhưng nguồn sai cũng không đạt.

### Bước 5. Chứng minh truy nguyên hai chiều và lịch sử

**Chiều xuôi:** từ từng hồ sơ gốc, chỉ được liên kết và đích của nó trong biểu diễn gộp.

**Chiều ngược:** từ LK7/K1 đọc lại được nguồn NB01; từ LK2/K0 và dòng nghĩa vụ đọc lại được nguồn NB02. Không trả lời chung “thuộc hồ sơ gộp” thay cho nguồn ban đầu.

Đối với GT0 → GT1, phải chỉ ra bản bằng chứng trước và bản kế tiếp, đồng thời giữ rõ phê duyệt riêng đã được dùng cho lần nghiệm thu này. Không xóa GT0 chỉ vì GT1 là bản được dùng hiện tại. Không hồi tố biến phê duyệt mới thành một phần của bản bằng chứng cũ.

### Bước 6. Kiểm tra tách lại cả hai nguồn

Trên giấy, bỏ lớp trình bày chung và đối chiếu lại với **cả NB01 lẫn NB02**, không chỉ nguồn được chọn trình bày trước:

- NB01 vẫn dẫn qua LK7 tới K1 với nội dung và vai trò nguồn không đổi.
- NB02 vẫn dẫn qua LK2 tới K0 với nội dung và vai trò nguồn không đổi.
- Toàn bộ nghĩa vụ 100000 điểm, có lịch sử từ một năm trước, vẫn thuộc LK2 và chỉ tính một lần.
- Không tồn tại dòng nghĩa vụ dư hoặc dòng liên kết dư được tạo từ trang chung.
- Không còn phạm vi xem mới phát sinh do cách trình bày chung; NB03 vẫn độc lập, không bị kéo vào.
- Lịch sử bằng chứng, phê duyệt và lần kiểm tra vẫn đọc được, không bị xóa theo trang chung.

“Tách lại” ở đây là phép đối chiếu khả năng khôi phục cách nhìn nguồn trên giấy, không phải hướng dẫn hoàn tác hay can thiệp hệ thống hồ sơ thật.

## 6. Ma trận tiêu chí và bằng chứng chấp nhận

| Mã | Tiêu chí | Bằng chứng cần thấy | Kết quả không chấp nhận |
|---|---|---|---|
| NT01 | Đúng cặp cùng danh tính trong bài | Xác nhận độc lập của giảng viên cho NB01/NB02; NB03 là đối tượng khác | Dùng giống tên/liên hệ để gộp NB03 |
| NT02 | Đủ lịch sử bằng chứng | GT0, GT1 và quan hệ kế tiếp đọc được | Chỉ còn GT1, mất dấu GT0 |
| NT03 | Đủ phê duyệt và đúng phạm vi | Phiếu giả lập đã ký, chỉ NB01/NB02, giữ nguồn/nghĩa vụ/vai trò | Thiếu ký, thiếu phạm vi hoặc dùng GT1 thay phiếu duyệt |
| NT04 | Đúng đường nguồn thứ nhất | NB01 → LK7 → K1 trước/sau/tách lại | Bất kỳ mắt xích nào bị thay |
| NT05 | Đúng đường nguồn thứ hai | NB02 → LK2 → K0 trước/sau/tách lại | Bất kỳ mắt xích nào bị thay |
| NT06 | Giữ nguyên nghĩa vụ | 100000 điểm không quy đổi, trên LK2, từ một năm trước | Mất lịch sử hoặc đổi chủ nhánh dù số không đổi |
| NT07 | Tính duy nhất, không bù trừ | Một nghĩa vụ tính một lần trong mỗi thời điểm; không chuyển sang LK7 | Cộng trùng, ghi 0 bằng bù trừ hoặc tạo dòng mới để thay dòng cũ |
| NT08 | Truy nguyên hai chiều | Đi từ mỗi nguồn tới đích và từ mỗi đích/dòng nghĩa vụ về đúng nguồn | Chỉ biết trang chung, không tìm được nguồn ban đầu |
| NT09 | Nội dung/vai trò không bị mở rộng | Bảng nguồn và bảng sau gộp khớp theo từng phạm vi | Trang chung cho xem thêm nhánh ngoài phạm vi |
| NT10 | Tách lại bảo toàn cả hai nguồn | Phiếu tách lại khớp cả NB01 và NB02, không dư liên kết/nghĩa vụ | Chỉ kiểm một nguồn hoặc để lại bản sao tính trùng |

Không sử dụng tỷ lệ “9/10 tiêu chí đạt” để bỏ qua một điều kiện bắt buộc. **Tất cả NT01–NT10 đều phải có bằng chứng đạt** mới chấp nhận bản chạy trong phạm vi bài. “Chưa đủ bằng chứng” cũng không được coi là đạt có điều kiện để tiếp tục gộp.

## 7. Sản phẩm mẫu: bộ biên bản nghiệm thu hoàn chỉnh

### 7.1. Ca đầu-cuối và biên bản đã điền đủ

**Đầu vào riêng của ca minh họa:** đề bài giả định giảng viên đã cấp và chốt trọn bộ phiếu dưới đây; người nghiệm thu chỉ đối chiếu, không tự tạo bằng chứng hoặc ký hộ. Các tên tờ giấy là vị trí tra cứu trong cùng một bộ minh họa, không phải mã định danh thật hay tài liệu đang tồn tại ở một cơ sở y tế. Không bổ sung nội dung chuyên môn cho K1/K0.

| Tờ giấy được đề bài cấp | Nội dung đã điền trong ca minh họa |
|---|---|
| Nguồn NB01 | NB01 → LK7 → K1; nhãn liên hệ khác NB02; nội dung chỉ gồm đường nguồn đã cho |
| Nguồn NB02 | NB02 → LK2 → K0; nghĩa vụ duy nhất trên LK2: 100000 điểm mô phỏng lớp học không quy đổi, có từ một năm trước |
| Bằng chứng | Giữ GT0 và GT1 cùng quan hệ GT0 → GT1; xác nhận độc lập của giảng viên: NB01/NB02 cùng danh tính dù khác nhãn liên hệ; NB03 khác danh tính dù cùng nhãn hiển thị/liên hệ với NB01; dấu xác nhận giả lập: đã xác nhận bởi vai trò giảng viên |
| Bảng vai trò nguồn | Vai trò nhánh LK7 chỉ đọc phiếu NB01/LK7/K1; vai trò nhánh LK2 chỉ đọc phiếu NB02/LK2/K0 và nghĩa vụ thuộc nhánh đó; người nghiệm thu và người ghi biên bản có phạm vi đối chiếu cả hai nhánh đã được cấp riêng ngay trong bảng nguồn |
| Phê duyệt riêng | Dấu ký giả lập: đã ký bởi người phê duyệt được chỉ định trong lớp. Chỉ cho phép trình bày NB01/NB02 để đối chiếu trên giấy; NB03 bị loại. Giữ hai nguồn, nghĩa vụ LK2, vai trò theo nguồn và lịch sử; bắt buộc đối chiếu tách lại cả hai; không cho phép thao tác hay giao dịch thật |
| Biểu diễn sau | Trang tổng quan dành riêng cho vai trò đã có phạm vi cả hai nhánh; ghi hai đường nguồn nguyên vẹn. Dòng nhắc nghĩa vụ chỉ tham chiếu về Nguồn NB02/LK2, không phải dòng cộng thêm. Vai trò chỉ có một nhánh không được nhận trang tổng quan hoặc nội dung nhánh kia |
| Tách lại | Bỏ lớp trình bày chung trên giấy, đối chiếu lại đủ hai phiếu nguồn; giữ các phiếu bằng chứng, phê duyệt và biên bản, không tạo bản sao tính nghĩa vụ |

**Luồng đối chiếu:** người nghiệm thu nhận đúng bộ phiếu trên, kiểm tra xác nhận đóng kín và phê duyệt riêng trước; sau đó đi theo từng đường nguồn, đối chiếu điểm/nghĩa vụ, so phạm vi vai trò, rồi đọc phiếu tách lại. Người ghi biên bản ghi kết quả sau cùng vào tờ Biên bản. Đây là rà soát giấy tờ, không phải quy trình chạy hoặc kiểm thử một hệ thống.

**Tờ đối chiếu trước/sau/tách lại đã điền:**

| Nội dung đối chiếu | Trước biểu diễn gộp | Sau biểu diễn gộp | Khi tách lại trên giấy |
|---|---|---|---|
| Đường nguồn thứ nhất | NB01 → LK7 → K1 | NB01 → LK7 → K1 | NB01 → LK7 → K1 |
| Đường nguồn thứ hai | NB02 → LK2 → K0 | NB02 → LK2 → K0 | NB02 → LK2 → K0 |
| Nghĩa vụ được tính | Một nghĩa vụ LK2/NB02, 100000 điểm không quy đổi, từ một năm trước | Chính nghĩa vụ LK2/NB02 đó; tính một lần, 100000 điểm; giữ mốc một năm | Chính nghĩa vụ LK2/NB02 đó; tính một lần, 100000 điểm; giữ mốc một năm |
| LK7 | Không mang nghĩa vụ LK2 | Không nhận nghĩa vụ hay bù trừ từ LK2 | Không có dòng nghĩa vụ chuyển sang hoặc còn sót |
| Vai trò chỉ có LK7 | Chỉ nhánh NB01/LK7/K1 | Vẫn chỉ nhánh NB01/LK7/K1 | Vẫn chỉ nhánh NB01/LK7/K1 |
| Vai trò chỉ có LK2 | Chỉ nhánh NB02/LK2/K0 và nghĩa vụ nguồn | Vẫn đúng nhánh và nghĩa vụ nguồn, không xem thêm LK7 | Vẫn đúng nhánh và nghĩa vụ nguồn, không xem thêm LK7 |
| Lịch sử và NB03 | GT0 → GT1 và phê duyệt tách riêng; NB03 ngoài phạm vi | Các phiếu gốc còn nguyên; NB03 ngoài phạm vi | Các phiếu gốc và biên bản còn nguyên; NB03 ngoài phạm vi |

**Tờ Biên bản đã điền, lần xem xét minh họa duy nhất:**

- Đối tượng/bản được xem xét: biểu diễn trên tờ Biểu diễn sau và tờ Tách lại của đúng bộ minh họa, đối chiếu tờ Nguồn NB01 và tờ Nguồn NB02 trong cùng bộ.
- Phạm vi: chỉ biểu diễn gộp NB01/NB02 trên giấy, không bao gồm NB03 và không thay đổi nguồn hoặc quyền.
- Xác nhận bằng chứng: vai trò giảng viên, dấu giả lập đã xác nhận tại tờ Bằng chứng. Phê duyệt: người được chỉ định, dấu giả lập đã ký tại tờ Phê duyệt riêng. Hai căn cứ độc lập, không dùng thay nhau.
- Người đối chiếu: vai trò người nghiệm thu được chỉ định trong Bảng vai trò nguồn; người ghi kết quả: vai trò người ghi biên bản trong cùng bảng. Phạm vi cả hai nhánh có sẵn từ bảng nguồn, không phát sinh nhờ trang chung.

| Tiêu chí | Quan sát và vị trí bằng chứng cụ thể | Kết quả |
|---|---|---|
| NT01 | Tờ Bằng chứng xác nhận cặp NB01/NB02; cả Biểu diễn sau và Tách lại đều không đưa NB03 vào | Đạt |
| NT02 | Tờ Bằng chứng còn GT0, GT1 và quan hệ kế tiếp; tờ Biểu diễn sau chỉ tham chiếu, không thay hoặc xóa GT0 | Đạt |
| NT03 | Tờ Phê duyệt riêng có dấu ký giả lập của vai trò hợp lệ, chỉ NB01/NB02, giữ nguồn/nghĩa vụ/quyền/lịch sử và yêu cầu tách lại | Đạt |
| NT04 | Dòng thứ nhất của tờ đối chiếu cho NB01 → LK7 → K1 giống nhau ở ba thời điểm | Đạt |
| NT05 | Dòng thứ hai của tờ đối chiếu cho NB02 → LK2 → K0 giống nhau ở ba thời điểm | Đạt |
| NT06 | Nguồn NB02, Biểu diễn sau và Tách lại cùng chỉ nghĩa vụ trên LK2/NB02, 100000 điểm không quy đổi, từ một năm trước | Đạt |
| NT07 | Dòng nhắc trên trang chung chỉ dẫn về đúng dòng nguồn LK2; từng thời điểm tính 100000 một lần; LK7 không nhận chuyển/bù trừ | Đạt |
| NT08 | Đọc xuôi đủ hai chuỗi; đọc ngược K1 → LK7 → NB01 và K0 → LK2 → NB02; dòng nghĩa vụ dẫn ngược LK2 → NB02, không dẫn về nguồn chung | Đạt |
| NT09 | Hai dòng vai trò trong tờ đối chiếu khớp Bảng vai trò nguồn ở cả ba thời điểm; trang tổng quan chỉ dành cho người vốn được xem cả hai; nội dung nguồn không bị thêm/bớt | Đạt |
| NT10 | Tờ Tách lại khớp cả hai nguồn, còn nguyên hai chuỗi/nội dung/vai trò và một nghĩa vụ LK2; không dư liên kết, nghĩa vụ hay phạm vi xem | Đạt |

- Kết luận đã ghi: **Đạt NT01–NT10 trong đúng phạm vi phê duyệt của ca giấy minh họa.** NB03 không thuộc phạm vi; không có quyền thực hiện gộp hoặc thanh toán thật.
- Sai lệch/bằng chứng thiếu: không phát hiện trong bộ minh họa đã cho; không mở rộng kết luận sang bộ phiếu khác.
- Dấu ghi nhận giả lập: người nghiệm thu đã xác nhận kết quả đối chiếu; người ghi biên bản đã ghi đủ NT01–NT10. Lần này không có biên bản lỗi trước đó; nếu có lần không đạt độc lập thì vẫn phải lưu riêng, không thay bằng biên bản đạt này.

**Vì sao chọn cách trình bày này:**

1. **Tách bằng chứng và phê duyệt:** kết luận cùng danh tính không tự cho phép trình bày chung. Hai vị trí chứng cứ giúp phát hiện phiếu đúng đối tượng nhưng thiếu thẩm quyền.
2. **Ghi đủ ba thời điểm theo từng nhánh:** tổng 100000 không phát hiện được hoán đổi LK7/LK2; đối chiếu quan hệ và chiều ngược mới thấy đúng nguồn hay không.
3. **Phân biệt tham chiếu với dòng nghĩa vụ:** trang chung không tạo một khoản mới. Giữ một nghĩa vụ với lịch sử một năm ngăn cộng trùng hoặc biến nghĩa vụ cũ thành mới.
4. **Đối chiếu vai trò và tách lại:** kết luận đạt phải bảo toàn cả nguồn khó thấy hơn là NB02, đồng thời ngăn người chỉ có một nhánh đọc thêm nhánh kia. Trang chung không phải bằng chứng cấp quyền.

### 7.2. Diễn giải kết luận đạt với đầu vào đầy đủ

Giả sử giảng viên cung cấp đủ bản nguồn, bảng vai trò nguồn, chuỗi GT0 → GT1 và phiếu phê duyệt giả lập đã ký đúng phạm vi. Người trình bày đưa ra trang chung NB01/NB02 nhưng vẫn để từng nhánh nguồn rõ ràng.

Người nghiệm thu chứng minh được:

- NB01 → LK7 → K1 và NB02 → LK2 → K0 còn nguyên ở cả ba thời điểm.
- Dòng nghĩa vụ duy nhất 100000 điểm vẫn thuộc LK2, vẫn ghi lịch sử từ một năm trước; trang chung chỉ nhắc lại để đối chiếu, không cộng thêm.
- Từ dòng nghĩa vụ trên trang chung truy ngược về NB02/LK2 được; không chỉ về NB01 hoặc một nguồn chung không phân biệt.
- GT0 và GT1 vẫn có lịch sử; phê duyệt đứng riêng, không bị dùng để ghi đè bằng chứng.
- Vai trò và nội dung nguồn không đổi; NB03 ở ngoài phạm vi dù có cùng nhãn với NB01.
- Phiếu tách lại thể hiện đủ cả hai bản nguồn, không dư nghĩa vụ và không mở rộng quyền.

**Kết luận mẫu:** “Đạt đối với biểu diễn gộp trên giấy của NB01/NB02 trong phạm vi phiếu phê duyệt đã ký. Hai đường nguồn, nội dung/vai trò và nghĩa vụ duy nhất 100000 điểm trên LK2 được bảo toàn; kiểm tra tách lại cả hai nguồn đạt. NB03 không thuộc phạm vi. Kết luận này không cho phép thực hiện thao tác trên hồ sơ thật hoặc giao dịch thật.”

### 7.3. Nhánh không đạt dù tổng số đúng

Bản trình bày giữ tổng 100000 nhưng đặt nghĩa vụ dưới LK7 để trang chung “dễ nhìn hơn”. Từ nghĩa vụ không còn lần được về NB02 → LK2 → K0.

**Kết luận:** không đạt NT06/NT07/NT08 theo sai lệch quan sát được. Việc các đường nguồn khác có thể vẫn đọc được không khắc phục được dòng nghĩa vụ đã bị chuyển nhánh. Số tổng đúng không cứu được việc đổi nguồn. Ghi rõ nhánh sai, giữ biên bản lần này và yêu cầu một bản trình bày sửa đổi để nghiệm thu lại; không sửa hộ rồi ký đạt cho bản cũ.

### 7.4. Nhánh chưa đủ bằng chứng

Bản trình bày đúng cả hai đường nguồn và giữ nguyên điểm, nhưng tập phiếu thiếu bảng vai trò nguồn. Người nghiệm thu không thể chứng minh rằng trang chung không mở rộng phạm vi xem.

**Kết luận:** chưa đủ bằng chứng NT09, chưa chấp nhận. Nêu đúng phần cần bổ sung là bảng vai trò/phạm vi nguồn được giảng viên chốt, không suy ra quyền từ cùng danh tính.

Nếu thiếu phiếu phê duyệt hoặc phiếu không nói rõ phạm vi, ghi **không đạt điều kiện NT03** và dừng quyết định đạt; không biến thiếu phê duyệt thành một lỗi tài liệu nhỏ có thể bỏ qua.

### 7.5. Hai nhánh bị từ chối dù có chữ ký và đủ mã

Hai nhánh sau là các lần xem xét độc lập, không nối tiếp hoặc cộng gộp với ca đạt ở mục 7.1. Đầu vào không nêu sai lệch được giữ như bộ minh họa.

| Nhánh | Sai lệch đã quan sát | Quyết định đã điền | Điều cần có trong bản trình bày lại |
|---|---|---|---|
| Sai phạm vi | Phiếu chỉ duyệt NB01/NB02 nhưng Biểu diễn sau thêm NB03 vì cùng nhãn với NB01; vai trò chỉ có LK7 cũng được xem dòng nghĩa vụ LK2 | **Không đạt NT01, NT03, NT09**. Chữ ký không bao trùm đối tượng/phạm vi ngoài phiếu; tổng đúng không khắc phục lộ nhánh | Bản sửa loại NB03, giới hạn lại phần trình bày theo Bảng vai trò nguồn; đối chiếu lại đủ tiêu chí, không xin ký bao trùm để hợp thức hóa bản sai |
| Hoán đổi nguồn | Có đủ sáu mã và tổng 100000 nhưng nối NB01 → LK2 → K0, NB02 → LK7 → K1; nghĩa vụ LK2 vì thế bị quy về NB01 | **Không đạt NT04, NT05, NT06, NT08**. Số lượng mã và tổng điểm không bảo toàn quan hệ nguồn | Bản sửa thể hiện NB01 → LK7 → K1 và NB02 → LK2 → K0, nghĩa vụ LK2/NB02 với mốc một năm; chỉ ra lại cả chiều xuôi/ngược và tách lại hai nguồn |

Mỗi biên bản không đạt ghi rõ chính bản bị lỗi và giữ nguyên kết quả đó. Nếu người trình bày nộp bản sửa, lập lần đối chiếu mới tham chiếu lần không đạt; không sửa phiếu phê duyệt, bằng chứng hoặc nguồn để làm bản cũ trông như đã đạt. Khi thiếu bằng chứng thay vì đã thấy lỗi, dùng kết luận “chưa đủ bằng chứng” như mục 7.4, không đổi thành đạt tạm thời.

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao không đạt | Cách ghi yêu cầu sửa/bổ sung |
|---|---|---|
| Gộp NB03 vì cùng nhãn với NB01 | Trái dữ kiện độc lập, ngoài phạm vi | Loại NB03 khỏi bản trình bày; đối chiếu lại cặp được phê duyệt |
| Từ chối NB01/NB02 chỉ vì khác liên hệ | Thay bằng chứng đóng kín bằng suy đoán nhãn | Đối chiếu xác nhận giảng viên, không xây quy tắc nhận dạng mới |
| Có GT1 là đủ để gộp | Bỏ cửa phê duyệt và lịch sử GT0 | Bổ sung/đối chiếu phiếu duyệt riêng và chuỗi bằng chứng đầy đủ |
| Chỉ giữ “đủ sáu mã” | Có thể đã hoán đổi quan hệ | Đối chiếu từng mắt xích của cả hai đường nguồn |
| Ghi trang chung thêm 100000 và cộng cả hai dòng | Nhân đôi một nghĩa vụ | Phân biệt dòng nguồn với tham chiếu; tính nghĩa vụ một lần |
| Giữ 100000 nhưng chuyển sang LK7 | Mất quy thuộc nguồn | Phục hồi cách thể hiện nghĩa vụ trên LK2 trong bản sửa, nghiệm thu lại |
| Tính thêm do nghĩa vụ đã một năm | Tự tạo dữ kiện ngoài bài | Giữ nguyên điểm cố định và thuộc tính lịch sử, không phát sinh tính toán |
| Tách lại chỉ kiểm NB01 | Không chứng minh NB02 còn nguyên | Đối chiếu lại cả hai nguồn và dòng nghĩa vụ trên LK2 |
| Trang chung cho mọi người xem cả hai nhánh | Mở rộng phạm vi theo cách trình bày | So bảng vai trò nguồn; yêu cầu bản sửa không tiết lộ ngoài phạm vi |
| Xóa biên bản lỗi sau khi sửa | Mất lịch sử quyết định | Giữ lần không đạt, liên kết rõ lần kiểm tra lại và kết quả mới |

## Bài thực hành

Dùng đúng bộ dữ kiện ở mục 2 và bảng vai trò giả định ở mục 7.1. Ngoài sai lệch được mô tả trong từng bài, đề bài cung cấp đủ các phiếu và dữ kiện đúng như ca minh họa, không cần tự suy đoán thông tin khác. Mỗi biến thể dưới đây là **một lần nghiệm thu độc lập**, không cộng gộp các biến thể thành một hồ sơ. Với mỗi biến thể, ghi: kết luận, tiêu chí liên quan, bằng chứng quan sát được và điều cần sửa/bổ sung trước lần kiểm tra lại.

Các bài đi từ nhận diện điều kiện chấp nhận, đến sai phạm phạm vi/nguồn và cuối cùng là tổng hợp một kết luận có chứng cứ. Đầu ra chung là bốn mục: quyết định, mã NT, vị trí bằng chứng, yêu cầu cho lần xem xét lại. Riêng bài 7 cần thêm bảng đủ NT01–NT10 và hai chuỗi ngược để chứng minh kết luận đạt.

1. Bản biểu diễn giữ hai đường nguồn, nghĩa vụ và vai trò; có GT0 → GT1 nhưng không có phiếu phê duyệt đã ký.
2. Đủ phê duyệt đúng phạm vi. NB03 được thêm vào trang chung vì cùng nhãn hiển thị/liên hệ với NB01.
3. Đủ phê duyệt và không có NB03. Cùng nghĩa vụ xuất hiện dưới LK2 và trên trang chung; trang tổng hợp cộng thành 200000 điểm.
4. Tổng vẫn 100000, nhưng đường của NB02 được trình bày thành NB02 → LK7 → K1; LK2 → K0 còn ở trang phụ không nêu nguồn.
5. Sau gộp mọi tiêu chí có vẻ đúng. Phiếu tách lại chỉ thể hiện NB01; người trình bày nói “NB02 chắc cũng giống vậy”.
6. Hai đường nguồn và tổng điểm đều đúng, nhưng quyền đọc nhánh LK2 được thêm cho một vai trò trước đây chỉ có phạm vi LK7.
7. Có đủ phê duyệt, hai đường nguồn, vai trò và lịch sử. Trang chung tham chiếu nghĩa vụ một lần trong tổng hợp; phiếu tách lại khớp cả hai nguồn, không có bản sao hoặc quyền mới.

<details>
<summary>Đáp án gợi ý cho 7 bài thực hành</summary>

- **Biến thể 1:** **không đạt NT03**. Vị trí thiếu là tờ Phê duyệt riêng: không có dấu ký giả lập của vai trò hợp lệ, dù tờ Bằng chứng có GT0 → GT1. GT1 không thay thế phê duyệt. Trước lần xem xét lại phải được cấp phiếu đã ký, đúng phạm vi; người nghiệm thu không tự ký hộ.
- **Biến thể 2:** **không đạt NT01/NT03**. Tờ Biểu diễn sau chứa NB03, trái xác nhận khác danh tính trên tờ Bằng chứng và phạm vi chỉ NB01/NB02 của Phê duyệt riêng. Bản sửa phải loại NB03 và được đối chiếu lại đúng cặp, không sửa bằng chứng để hợp thức hóa bản sai.
- **Biến thể 3:** **không đạt NT07**. Tờ Biểu diễn sau cộng dòng nhắc và dòng LK2 thành 200000; Nguồn NB02 chỉ có một nghĩa vụ 100000 điểm. Bản sửa phải ghi trang chung là tham chiếu không cộng thêm, giữ nguyên nghĩa vụ LK2/NB02 và đối chiếu lại tổng từng thời điểm.
- **Biến thể 4:** **không đạt NT05/NT08, đồng thời chưa chứng minh được NT06**. Tờ Biểu diễn sau nối NB02 tới LK7/K1, trong khi Nguồn NB02 là NB02 → LK2 → K0; trang phụ giữ mã nhưng mất quy thuộc nguồn. Bản sửa cần nối đúng chuỗi, chỉ được nghĩa vụ LK2/NB02 với mốc một năm, đọc lại chiều xuôi/ngược và tách lại hai nguồn.
- **Biến thể 5:** **chưa đủ bằng chứng NT10, chưa chấp nhận**. Vị trí thiếu là tờ Tách lại: không có đối chiếu nguồn NB02 với Nguồn NB02. Phải bổ sung kết quả đối chiếu cả NB02/LK2/K0, nghĩa vụ, vai trò và không dư bản sao; lời suy đoán không thay kết quả giấy.
- **Biến thể 6:** **không đạt NT09**. Tờ Biểu diễn sau cho vai trò chỉ có LK7 đọc dòng LK2, vượt Bảng vai trò nguồn. Bản sửa phải giữ phạm vi ban đầu, không cho vai trò một nhánh nhận phần nhánh còn lại; so lại cả trước/sau/tách lại. Giữ số và liên kết không bù được việc mở rộng quyền.
- **Biến thể 7:** đạt trong phạm vi giấy, vì tất cả điều kiện đều có bằng chứng. Bảng kết quả cần ghi NT01: xác nhận NB01/NB02, loại NB03 tại Bằng chứng; NT02: GT0 → GT1 còn nguyên; NT03: Phê duyệt riêng đã ký, đúng phạm vi; NT04: NB01 → LK7 → K1; NT05: NB02 → LK2 → K0; NT06: 100000 điểm không quy đổi, thuộc LK2/NB02 từ một năm trước; NT07: tính một lần, không chuyển/bù trừ; NT08: chiều xuôi như trên, ngược K1 → LK7 → NB01 và K0 → LK2 → NB02, nghĩa vụ về LK2 → NB02; NT09: vai trò/nội dung đối chiếu khớp Bảng vai trò nguồn, không thêm quyền; NT10: Tách lại khớp cả hai nguồn và không dư bản sao. Vị trí tra cứu là các tờ đã chỉ rõ ở mục 7.1; không có yêu cầu sửa trong lần này và không tự mở rộng kết luận sang hồ sơ khác.

</details>

## Câu hỏi tự kiểm tra

1. Kết quả xác minh cùng danh tính và phiếu phê duyệt khác nhau ở câu hỏi mà chúng trả lời như thế nào?
2. Vì sao một tập đủ NB01, NB02, LK7, LK2, K1, K0 vẫn có thể không đạt nghiệm thu?
3. Phân biệt “chưa đủ bằng chứng” với “không đạt do sai lệch quan sát được”. Hai kết luận có cho phép chấp nhận tạm không?
4. Tại sao ba thời điểm đều ghi 100000 không có nghĩa tổng nghĩa vụ là 300000? Khi nào dòng trên trang chung trở thành lỗi cộng trùng?
5. Vì sao xác minh NB01/NB02 cùng danh tính không cho phép vai trò chỉ có LK7 đọc phần LK2?
6. Khi bỏ lớp trình bày chung, cần giữ những dấu vết nào ngoài hai đường nguồn, và vì sao không được xóa lần không đạt trước đó?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Xác minh trả lời cặp nào cùng/khác danh tính theo bằng chứng đóng kín của giảng viên; phê duyệt trả lời ai cho phép trình bày đối tượng nào trong giới hạn nào. GT1 không thay phiếu duyệt, vì bằng chứng không cấp thẩm quyền.
2. Mã có thể đủ nhưng quan hệ bị nối sai, chẳng hạn NB01 đi tới LK2. Phải đối chiếu từng mắt xích và chiều ngược, không chỉ đếm nhãn.
3. “Chưa đủ bằng chứng” là không có căn cứ để chứng minh một tiêu chí, ví dụ thiếu bảng vai trò. “Không đạt” dùng khi đã quan sát vi phạm, ví dụ cấp phần LK2 cho vai trò chỉ có LK7. Cả hai đều chưa được chấp nhận; thiếu điều kiện phê duyệt bắt buộc cũng không được bỏ qua dù sản phẩm còn lại đúng.
4. Đó là cùng một nghĩa vụ cố định được đối chiếu qua ba thời điểm, không phải ba nghĩa vụ độc lập. Dòng trên trang chung chỉ tham chiếu; nếu cùng dòng đó được cộng bên cạnh dòng LK2 để thành 200000 thì không đạt NT07.
5. Danh tính là thuộc tính đối tượng, phạm vi xem là giới hạn của vai trò theo nguồn và mục đích đã cho. Cách trình bày chung không cấp thêm quyền; phải so bảng nguồn trước/sau chứ không suy ra từ GT1.
6. Giữ GT0 → GT1, xác nhận độc lập, phê duyệt riêng, vai trò/nội dung nguồn, mốc một năm của nghĩa vụ và biên bản từng lần đối chiếu. Tách lại không được xóa lịch sử, vì người đọc cần biết bản nào sai, bản nào được sửa và kết luận dựa trên bằng chứng nào.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng bộ phiếu/bản trình bày được đối chiếu, không trộn các lần độc lập.
- [ ] Đối chiếu xác nhận độc lập của giảng viên: NB01/NB02 cùng danh tính dù khác liên hệ; NB03 khác và bị loại dù trùng nhãn.
- [ ] Giữ cả GT0, GT1 và quan hệ kế tiếp; không diễn giải nội dung đóng kín thành quy tắc nhận dạng.
- [ ] Tìm thấy phê duyệt riêng đã ký giả lập bởi vai trò được chỉ định, đúng NB01/NB02 và đúng giới hạn giấy.
- [ ] Chỉ ra NB01 → LK7 → K1 tại trước/sau/tách lại, không hoán đổi mắt xích.
- [ ] Chỉ ra NB02 → LK2 → K0 tại trước/sau/tách lại, không thay nguồn bằng trang chung.
- [ ] Giữ một nghĩa vụ 100000 điểm mô phỏng không quy đổi trên LK2/NB02 với lịch sử từ một năm trước; không thêm lãi/phí.
- [ ] Đối chiếu từng thời điểm tính đúng một lần; trang chung chỉ tham chiếu, không chuyển hoặc bù trừ vào LK7.
- [ ] Đọc ngược từ K1/LK7 về NB01 và từ K0/LK2 cùng dòng nghĩa vụ về NB02.
- [ ] So nội dung/vai trò theo bảng nguồn; người chỉ có một nhánh không được xem nhánh còn lại hoặc trang tổng quan của cả hai.
- [ ] Đối chiếu tách lại đủ hai nguồn, không dư nghĩa vụ/liên kết; giữ lịch sử bằng chứng, phê duyệt và từng biên bản.
- [ ] Ghi đủ kết quả NT01–NT10; nếu lỗi hoặc thiếu bằng chứng thì chưa chấp nhận, không suy rộng sang thao tác thật.

## 8. Mẫu kết luận ngắn và ghi nhớ

Một biên bản sử dụng được cần nêu rõ đối tượng/bản được kiểm, phạm vi phiếu duyệt, từng tiêu chí, bằng chứng, sai lệch và kết luận. Với tiêu chí chưa đủ thông tin, ghi chính xác bằng chứng thiếu. Với lỗi đã thấy, ghi không đạt thay vì gọi chung là “cần xem thêm”. Lần kiểm tra lại không thay thế hoặc xóa lần trước.

Khung trống dưới đây chỉ để người học tự điền khi làm bài, không thay thế bộ biên bản đã điền đủ tại mục 7.1. Các ô trong ngoặc vuông là nhãn hướng dẫn của biểu mẫu, không phải kết luận nghiệm thu sẵn có.

```text
Đối tượng: Biểu diễn gộp trên giấy NB01/NB02; NB03 ngoài phạm vi.
Bản nguồn và bản trình bày được kiểm: [ghi theo tập phiếu của lớp].
Bằng chứng: GT0 → GT1 và xác nhận độc lập của giảng viên.
Phê duyệt giả lập đã ký/phạm vi: [đối chiếu phiếu riêng; thiếu thì không chấp nhận].
Đường 1: NB01 → LK7 → K1 [kết quả và vị trí bằng chứng].
Đường 2: NB02 → LK2 → K0 [kết quả và vị trí bằng chứng].
Nghĩa vụ: 100000 điểm mô phỏng lớp học không quy đổi, trên LK2,
          có lịch sử từ một năm trước, tính một lần, không bù trừ vào LK7.
Nội dung/vai trò nguồn, truy nguyên hai chiều, lịch sử: [kết quả].
Tách lại cả NB01 và NB02, không dư bản sao/không mở rộng quyền: [kết quả].
Kết luận: [đạt / không đạt / chưa đủ bằng chứng] trong phạm vi đã nêu.
Sai lệch hoặc bằng chứng cần bổ sung: [ghi cụ thể, không tự sửa hộ].
```

**Ghi nhớ:** Cùng danh tính không xóa được khác biệt về nguồn. Nghiệm thu gộp hồ sơ trùng chỉ đạt khi có bằng chứng riêng, phê duyệt riêng và đối chiếu được mọi bất biến. Phải giữ **NB01 → LK7 → K1**, **NB02 → LK2 → K0** và nghĩa vụ **100000 điểm** duy nhất trên LK2, đồng thời chứng minh cả hai nguồn vẫn nguyên vẹn khi tách lại trên giấy.

## Tài liệu tham khảo

Các nguồn sau được dùng để tra cứu khái niệm; bộ phiếu và NT01–NT10 là quy ước học tập của bài, không phải quy trình triển khai hay chứng nhận tuân thủ chuẩn. Nghĩa vụ 100000 điểm, mốc một năm và giới hạn vai trò do tình huống giả định ấn định, không được suy ra từ các chuẩn này.

1. [HL7 FHIR R4 – Patient, mục 8.1.4 Linking Patients và 8.1.9 Merging records](https://hl7.org/fhir/R4/patient.html): tra cứu sự phân biệt quan hệ liên kết giữa hồ sơ và chức năng gộp; phần R4 này không quy định chức năng gộp hay bắt buộc di chuyển dữ liệu. Bài chỉ vận dụng phân biệt đó để đối chiếu quan hệ trên giấy, không hướng dẫn thao tác gộp.
2. [HL7 FHIR R4 – Provenance](https://hl7.org/fhir/R4/provenance.html): tra cứu vai trò của nguồn gốc, bên tham gia và phiên bản trong việc giải thích một bản ghi; hỗ trợ đọc lý do phải giữ GT0 → GT1 và phân biệt nguồn ban đầu với biểu diễn sau.
3. [HL7 FHIR R4 – Security Labels](https://hl7.org/fhir/R4/security-labels.html): tra cứu mối liên hệ giữa thông tin bảo vệ, chính sách và nghĩa vụ xử lý dữ liệu; nhãn không tự thay thế đầy đủ chính sách cho phép. Trong bài, việc không mở rộng quyền được đối chiếu bằng bảng vai trò trên giấy, không bằng thử truy cập.
