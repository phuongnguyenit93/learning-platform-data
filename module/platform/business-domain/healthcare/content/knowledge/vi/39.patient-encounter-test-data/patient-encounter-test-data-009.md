# Bộ dịch vụ đã thu tiền có giảm phí, hủy và hoàn một phần

> **Trọng tâm bài học:** Lập phiếu nghiệm thu bảng tĩnh, trong đó mỗi kết luận gắn với đúng phạm vi dữ kiện, vai trò giá trị và câu hỏi đang kiểm tra. **Nguyên tắc cốt lõi:** Phép tính khớp chỉ chứng minh kết quả số học; danh tính bản ghi, quan hệ nguồn và số bản ghi riêng cần bằng chứng tương ứng, không được suy ra từ các số trùng nhau.

## Mục tiêu học tập

- Tính giá trị sau quy tắc giảm của DV3 và đối chiếu nhãn đảo với đúng cơ sở so sánh.
- Tách sai lệch trong từng đoạn của dãy LK7 khỏi sai lệch của toàn dãy.
- Giữ riêng từng thành phần B và C, đồng thời loại dữ kiện LK2 ra khỏi phạm vi LK7.
- Nêu trường còn thiếu trước khi phân loại bản ghi đảo và dòng hiển thị lặp.
- Viết tiêu chí nghiệm thu có đầu vào, phép đối chiếu, kết quả mong đợi và giới hạn kết luận.

> **Phạm vi học tập:** Bài thuộc BUSINESS_DOMAIN_HEALTHCARE, tập trung vào phân tích vận hành cơ sở y tế bằng phiếu nghiệm thu dữ liệu. Các từ “thu tiền”, “giảm phí”, “hủy” và “hoàn” trong tiêu đề chỉ là nhãn tình huống của lớp học. Mọi con số dưới đây là **điểm mô phỏng do giảng viên cung cấp, không quy đổi**, không phải tiền, công nợ, quyền lợi hay điều kiện được hưởng dịch vụ. Bài chỉ đọc bảng tĩnh, kiểm tra phép tính và sự khớp nhau của các trường đã biết; không hướng dẫn thực hiện giao dịch, thay đổi hệ thống hoặc xử lý chuyên môn y tế.

## 1. Bài toán phân tích

Một bộ dữ liệu có thể đồng thời chứa giá trị cơ sở, quy tắc giảm, giá trị sau giảm, bản ghi đảo và nhiều dòng hiển thị cùng một bản ghi. Nếu người phân tích cộng tất cả những số nhìn thấy, kết quả có thể đúng về phép cộng nhưng sai về ý nghĩa.

Trong phân tích nghiệp vụ vận hành, cần trả lời riêng bốn câu hỏi:

1. Con số thuộc bộ dữ liệu và đối tượng nào?
2. Nó biểu diễn giá trị cơ sở, giá trị sau quy tắc hay giá trị của bản ghi đảo?
3. Dòng đang xem là một bản ghi riêng hay chỉ là lần hiển thị khác của bản ghi đã có?
4. Kết luận nào có đủ trường dữ liệu để nghiệm thu, kết luận nào còn thiếu bằng chứng?

Mục tiêu của bài là lập một **phiếu nghiệm thu** có thể được người khác kiểm tra lại bằng đúng dữ kiện nguồn. Người học không được dùng kết quả số học để tự xác lập một nghiệp vụ đã diễn ra, ai phải chịu trách nhiệm tài chính, ai có quyền nhận một giá trị hay trạng thái nào có hiệu lực.

## 2. Từ vựng dùng trong phiếu nghiệm thu

| Khái niệm | Nghĩa trong bài | Không được tự suy ra |
|---|---|---|
| Giá trị cơ sở | Điểm trước quy tắc giảm của tình huống đã cho | Giá trị đang có hiệu lực, giá trị đã ghi nhận hay giá trị đảo |
| Quy tắc giảm | Quy tắc số học giả định, chỉ áp dụng trong đúng tình huống được nêu | Chính sách thực tế hoặc quy tắc mặc nhiên cho tình huống khác |
| Giá trị sau giảm | Kết quả từ đúng cơ sở và quy tắc đã biết | Việc một giao dịch đã hoàn tất |
| Bản ghi đảo | Đối tượng riêng mang nhãn đảo và có quan hệ nguồn cần được chứng minh | Bản sao hiển thị hoặc quyền được “hoàn” |
| Dòng hiển thị lặp | Nhiều lần trình bày của cùng một bản ghi nguồn, nếu đủ bằng chứng định danh | Một bản ghi mới chỉ vì nó xuất hiện thêm một lần |
| Snapshot | Ảnh chụp dữ liệu tĩnh tại một vị trí trong dãy được giảng viên cho sẵn | Lệnh chuyển trạng thái hoặc chứng cứ về hoạt động ngoài bảng |
| Nguồn bất biến | Giá trị và ngữ cảnh nguồn được giữ nguyên để đối chiếu | Một ô có thể thay bằng kết quả người học muốn thấy |

“Đảo” không đồng nghĩa với “hiển thị lặp”. Một bản ghi đảo cần có danh tính và quan hệ nguồn riêng; một dòng hiển thị lặp không tạo thêm danh tính nghiệp vụ. Hai dòng có cùng số điểm chưa đủ để quyết định chúng thuộc loại nào.

Trong bài này, khi nguồn ghi giá trị đảo là một độ lớn dương, người học so sánh độ lớn đó. Không tự gắn dấu âm, tự chọn quy ước chiều hoặc bù trừ các dòng nếu nguồn chưa cho quy ước tương ứng.

## 3. Hai phạm vi độc lập

Bài sử dụng hai tập dữ kiện độc lập. Chúng phục vụ hai câu hỏi nghiệm thu khác nhau và **không được cộng dồn với nhau**.

### 3.1. Phạm vi DV3: đúng cơ sở cho nhãn đảo

Giảng viên cung cấp:

| Trường | Giá trị tĩnh |
|---|---:|
| Đối tượng của bài tính | DV3 |
| Giá trị cơ sở | 200000 điểm mô phỏng |
| Quy tắc giảm giả định | 10% trên giá trị cơ sở |
| Giá trị sau giảm | 180000 điểm mô phỏng |
| Giá trị trên nhãn đảo cần đối chiếu | 180000 điểm mô phỏng |
| Đơn vị | Điểm mô phỏng không quy đổi |

Dữ kiện trên đủ để nghiệm thu **phép tính sau giảm và sự khớp số học của nhãn đảo**. Chúng chưa cung cấp toàn bộ định danh bản ghi, quan hệ nguồn, phiên bản hay quy ước chiều cần thiết để nghiệm thu đầy đủ danh tính của bản ghi đảo.

Không lấy 200000 làm giá trị đảo chỉ vì đó là giá trị cơ sở. Giá trị cơ sở và giá trị sau giảm là hai trường khác nghĩa, dù cùng thuộc DV3.

### 3.2. Phạm vi LK7: chênh lệch từng đoạn và toàn dãy

Giảng viên cung cấp một dãy snapshot tĩnh:

| Vị trí trong dãy | Giá trị snapshot | Chênh lệch so với vị trí liền trước |
|---|---:|---:|
| Đầu dãy LK7 | 900000 | Không áp dụng |
| Giữa dãy LK7 | 600000 | -300000 |
| Cuối dãy LK7 | 150000 | -450000 |

Mọi giá trị trong bảng đều dùng điểm mô phỏng không quy đổi. Mũi tên sau chỉ thể hiện thứ tự trình bày snapshot, không phải hướng dẫn thực hiện:

**900000 → 600000 → 150000**

Dữ kiện thành phần được cho riêng cho phần chênh lệch thứ hai:

| Thành phần trong LK7 | Giá trị tĩnh | Cách giữ phạm vi |
|---|---:|---|
| B, thành phần thứ nhất | 200000 | Giữ riêng thành phần, không thay bằng giá trị DV3 |
| B, thành phần thứ hai | 150000 | Giữ riêng với thành phần thứ nhất của B |
| C | 100000 | Giữ riêng với B |
| Tổng hai thành phần B | 350000 | Kết quả cộng từ hai thành phần B |
| Tổng B và C | 450000 | Độ lớn khớp chênh lệch thứ hai |

Một dữ kiện cũ mang phạm vi **LK2 có giá trị 100000** không thuộc bộ LK7 này. Việc nó có cùng số điểm với C không biến nó thành C và không cho phép cộng vào LK7.

Không có thông tin về cơ cấu thành phần của chênh lệch thứ nhất 300000. Không tự đặt tên thành phần, không phân bổ ngược và không dùng DV3 để lấp phần thiếu.

## 4. Phiếu nghiệm thu cần những trường nào?

Phiếu nghiệm thu không chỉ có ô “đúng/sai”. Nó phải cho biết **đúng đối với câu hỏi nào** và **dựa trên những trường nào**.

| Nhóm trường | Cần ghi trong phiếu | Mục đích |
|---|---|---|
| Phạm vi | DV3, LK7 hoặc LK2; không để trống | Tránh ghép dữ liệu độc lập |
| Câu hỏi nghiệm thu | Kiểm tra số học, quan hệ nguồn hay hiển thị lặp | Giới hạn kết luận |
| Vị trí nguồn | Ô/bảng hoặc nhãn nguồn do giảng viên cung cấp | Người khác tìm lại được dữ kiện |
| Vai trò giá trị | Cơ sở, sau giảm, nhãn đảo, snapshot, thành phần | Tránh lấy đúng số nhưng sai nghĩa |
| Đơn vị | Điểm mô phỏng không quy đổi | Không gán nghĩa tiền tệ |
| Quy tắc áp dụng | 10% cho DV3; phép trừ snapshot cho LK7 | Không lan quy tắc giữa các phạm vi |
| Định danh bản ghi nguồn | Giá trị do nguồn cung cấp hoặc ghi rõ chưa có | Phân biệt bản ghi với số hiển thị |
| Quan hệ đảo và phiên bản | Nguồn liên quan, bản ghi đảo riêng, phiên bản nếu có | Tránh xóa nhầm dấu vết nguồn |
| Quy ước chiều | Độ lớn hoặc dấu, chỉ khi nguồn đã chỉ rõ | Tránh tự bù trừ |
| Kết quả và giới hạn | Đạt số học, không đạt số học hoặc chưa đủ dữ kiện cho câu hỏi đã nêu | Không biến một phép tính đúng thành nghiệm thu toàn bộ |

Các trường cần thiết phụ thuộc vào câu hỏi:

- Kiểm tra `200000 × 10%` cần biết giá trị cơ sở, tỷ lệ, phạm vi và đơn vị.
- Kiểm tra nhãn đảo có khớp giá trị sau giảm cần thêm giá trị nhãn đảo và ý nghĩa của nó.
- Xác định hai dòng có phải cùng bản ghi cần bằng chứng định danh và ngữ cảnh nguồn. Phép so sánh số điểm không thay thế những trường này.
- Kết luận về đầy đủ một bản ghi đảo cần quan hệ nguồn và định danh riêng, không chỉ một nhãn có số khớp.

Không bắt người học tự điền một giá trị định danh chưa được cung cấp. Ô đó phải ghi “chưa có trong nguồn”, cùng câu hỏi nào đang bị chặn bởi phần thiếu.

## 5. Sản phẩm mẫu DV3: phiếu nghiệm thu hoàn chỉnh

### 5.1. Tách đầu vào khỏi kết luận

Đầu vào cố định là 200000 điểm và quy tắc giảm giả định 10%. Giá trị giảm và giá trị sau giảm là hai kết quả khác nhau:

- Phần giảm: **200000 × 10% = 20000** điểm.
- Sau giảm: **200000 − 20000 = 180000** điểm.
- Đối chiếu nhãn đảo: **180000 = 180000**.

Kết luận phù hợp: **Nhãn đảo khớp giá trị sau giảm về số học trong phạm vi DV3.**

Kết luận vượt dữ kiện: “Bản ghi đảo đã hoàn tất”, “được hoàn 180000” hoặc “đã nhận lại 180000”. Bảng tĩnh không chứng minh những phát biểu đó.

### 5.2. Phiếu nghiệm thu mẫu

| Câu hỏi | Đầu vào biết đủ | Kết quả mong đợi | Kết quả theo bảng tĩnh | Nhận định |
|---|---|---|---|---|
| Giá trị sau giảm có đúng quy tắc không? | DV3; cơ sở 200000; giảm 10%; đơn vị điểm | 180000 | 180000 | Đạt số học |
| Nhãn đảo có khớp giá trị sau giảm không? | DV3; sau giảm 180000; nhãn đảo 180000 | Hai giá trị bằng nhau | 180000 = 180000 | Đạt số học |
| Nếu ai dùng 200000 làm giá trị đối chiếu nhãn đảo thì sao? | Cơ sở 200000 khác sau giảm 180000 | Phải dùng đúng vai trò giá trị | 200000 ≠ 180000 | Không đạt tiêu chí khớp giá trị sau giảm |
| Có thể xác nhận đầy đủ danh tính và quan hệ nguồn của bản ghi đảo không? | Chưa có các định danh và quan hệ nguồn đầy đủ | Đủ bằng chứng riêng cho câu hỏi này | Còn thiếu | Chưa đủ dữ kiện |

Chênh lệch giữa 200000 và 180000 là **20000 điểm**. Đây là chênh lệch số học để giải thích sai cơ sở so sánh; không phải một khoản phải thu, phải trả hay được nhận.

### 5.3. Điểm thiết kế của phiếu

Ba lựa chọn thiết kế giúp người đọc kiểm tra lại sản phẩm ở mục 5.2:

1. **Tách vai trò của giá trị:** Giữ cột cơ sở và sau giảm riêng để một con số đúng không bị dùng cho câu hỏi sai. Vì vậy, 200000 vẫn là đầu vào, còn 180000 là giá trị đối chiếu nhãn đảo.
2. **Nghiệm thu theo từng câu hỏi:** Tách hai hàng số học khỏi hàng danh tính và quan hệ nguồn. Cách tách này cho phép hai hàng đầu đạt, trong khi hàng cuối vẫn ghi “chưa đủ dữ kiện”, không buộc toàn phiếu thành một kết luận chung.
3. **Giữ căn cứ và giới hạn cạnh kết quả:** Mỗi hàng nêu đầu vào đã biết, mong đợi và nhận định; người đọc lần ngược được về bảng DV3 ở mục 3.1. Trường chưa có vẫn để “chưa có trong nguồn”, không tạo mã giả để làm phiếu trông đầy đủ.

Phiếu giữ cả 200000 và 180000 trong đúng cột. Nó không ghi đè giá trị cơ sở bằng giá trị sau giảm. Phần nhận xét trỏ về dữ kiện gốc, còn phần tính toán nằm trong ô kết quả đối chiếu.

Nếu nhãn đảo không khớp kết quả mong đợi, người học ghi “không khớp” và chỉ rõ hai trường đang so sánh. Bài tập không yêu cầu sửa bản ghi nguồn, tạo bản ghi mới hoặc thực hiện bất kỳ hoạt động nào ngoài phiếu.

### 5.4. Tiêu chí chấp nhận và điểm kết thúc ca

| Cho trước | Khi người học đối chiếu | Thì phiếu phải thể hiện |
|---|---|---|
| DV3 có cơ sở 200000 và nhãn giảm 10% do giảng viên cho | Tính phần giảm rồi giá trị sau giảm | 20000 và 180000 điểm; không ghi đè cơ sở 200000 |
| Giá trị sau giảm và nhãn đảo đều 180000 | Kiểm tra phép bằng nhau | “Đạt khớp số học”; không mở rộng thành xác nhận nghiệp vụ |
| Nguồn chưa cung cấp đủ định danh, phiên bản và quan hệ nguồn | Đặt câu hỏi về đầy đủ chứng cứ bản ghi đảo | “Chưa đủ dữ kiện” cùng danh sách trường thiếu, dù hai số đã khớp |
| Cơ sở 200000 bị dùng nhầm làm giá trị sau giảm | Rà lại vai trò hai trường ở mục 3.1 | Ghi lỗi cơ sở so sánh, chênh 20000 điểm; dữ kiện nguồn giữ nguyên |

Ca kết thúc khi phiếu ở mục 5.2 và các tiêu chí trên nhất quán: hai kiểm tra số học đạt, cách dùng sai cơ sở không đạt, câu hỏi quan hệ nguồn còn thiếu chứng cứ. **Nhánh biên thiếu chứng cứ không bị đổi thành “đạt” chỉ để hoàn tất phiếu.** Giảng viên là người cung cấp dữ kiện; người học chỉ lập sản phẩm phân tích tĩnh để người đọc kiểm tra lại.

## 6. Ca mẫu LK7: một phần khác toàn dãy như thế nào?

### 6.1. Đọc đúng từng đoạn

Trong LK7:

- Chênh lệch thứ nhất: **600000 − 900000 = -300000**.
- Chênh lệch thứ hai: **150000 − 600000 = -450000**.
- Chênh lệch toàn dãy: **150000 − 900000 = -750000**.

Kiểm tra chéo:

**-300000 + (-450000) = -750000**

Độ lớn của chênh lệch thứ hai là **450000**, còn độ lớn của chênh lệch toàn dãy là **750000**. Hai số trả lời hai câu hỏi khác nhau. Gọi 450000 là độ lớn thay đổi của toàn dãy là sai phạm vi, dù 450000 đã được tính đúng cho đoạn thứ hai.

### 6.2. Giữ riêng B và C

Đối chiếu thành phần của chênh lệch thứ hai:

- B: **200000 + 150000 = 350000**.
- C: **100000**.
- B và C: **350000 + 100000 = 450000**.

Tổng B và C khớp độ lớn chênh lệch thứ hai về số học. Bảng tổng hợp vẫn phải giữ hai thành phần của B và phần C riêng biệt để người khác truy ngược phép cộng.

Ba giới hạn quan trọng:

1. Sự khớp số học không tự chứng minh quan hệ định danh giữa từng thành phần và từng bản ghi. Câu hỏi đó vẫn cần trường nguồn đầy đủ.
2. Không lấy 200000 của B làm giá trị cơ sở của DV3. Trùng số không tạo quan hệ.
3. Không cộng thêm 100000 của LK2. Nó nằm ngoài phạm vi, kể cả khi bản hiển thị cũ còn xuất hiện cạnh bảng mới.

### 6.3. Phiếu nghiệm thu mẫu

| Tiêu chí | Dữ kiện được dùng | Mong đợi | Kết luận trong phạm vi |
|---|---|---:|---|
| Chênh lệch đoạn thứ nhất | 900000 và 600000 của LK7 | -300000 | Khớp số học |
| Chênh lệch đoạn thứ hai | 600000 và 150000 của LK7 | -450000 | Khớp số học |
| Chênh lệch toàn dãy | 900000 và 150000 của LK7 | -750000 | Khớp số học |
| Tổng hai thành phần B | 200000 và 150000 của B | 350000 | Khớp số học |
| Tổng B và C | 350000 của B và 100000 của C | 450000 | Khớp độ lớn đoạn thứ hai |
| Loại dữ kiện ngoài phạm vi | LK2 cũ, 100000 | Không đưa vào LK7 | Phải giữ riêng nguồn LK2 |

Dãy snapshot minh họa vì sao phải nói rõ “một đoạn” hay “toàn dãy” khi đọc nhãn tình huống “hoàn một phần”. Nó không đủ để xác lập hoạt động hoàn, người nhận, quyền nhận hoặc trạng thái thực tế nào.

## 7. Bản ghi đảo và hiển thị lặp: hai vấn đề nghiệm thu riêng

Giả sử người học nhìn thấy nhiều dòng có số 180000 cạnh nhãn DV3. Chỉ với thông tin đó, có ít nhất hai khả năng cần phân biệt:

- Một bản ghi nguồn được trình bày ở nhiều vị trí.
- Các bản ghi riêng có cùng số điểm, trong đó có thể có bản ghi mang nhãn đảo.

Không chọn khả năng nào chỉ vì số điểm trùng nhau.

| Bằng chứng đang có | Kết luận được phép | Kết luận chưa được phép |
|---|---|---|
| Hai dòng cùng số điểm nhưng không có định danh | Số hiển thị bằng nhau | Cùng bản ghi hoặc đã phát sinh đảo |
| Nguồn xác nhận cùng định danh bản ghi, cùng phạm vi và cùng phiên bản, chỉ khác vị trí trình bày | Có cơ sở phân loại là hiển thị lặp của cùng bản ghi | Cộng thành hai bản ghi riêng |
| Nguồn cung cấp định danh riêng của bản ghi đảo, quan hệ tới nguồn và vai trò của từng bản ghi | Có cơ sở đối chiếu bản ghi đảo riêng với nguồn | Xóa bản ghi nguồn vì đã có dòng đảo |
| Định danh hoặc phiên bản mâu thuẫn | Ghi nhận mâu thuẫn và phần chưa nghiệm thu được | Tự chọn dòng thuận với kết quả mong muốn |

Các hàng trên là tiêu chí đọc chứng cứ, không phải dữ kiện mới khẳng định bộ DV3 hiện có đủ các trường đó. Với bộ DV3 được cho ở mục 3.1, chỉ nghiệm thu được các câu hỏi số học đã nêu.

### Bảo toàn dấu vết nguồn

Phiếu nghiệm thu cần tách ba lớp:

1. **Nguồn được cung cấp:** giữ nguyên giá trị, nhãn, phạm vi và phiên bản nếu có.
2. **Kết quả đối chiếu:** phép tính và nhận định của người học.
3. **Thông tin còn thiếu:** định danh, quan hệ nguồn hoặc quy ước chưa có.

Không sửa lớp nguồn để làm cho phép đối chiếu đạt. Nếu đề được giảng viên bổ sung, phiếu phải phân biệt dữ kiện ban đầu và phần bổ sung, không trình bày phần bổ sung như thể nó luôn có sẵn.

Các vai trò cũng tách riêng: giảng viên cung cấp dữ kiện và ý nghĩa nhãn; người học lập phiếu; người đọc nghiệm thu kiểm tra căn cứ của kết luận. Một kết quả cộng đúng không trao cho người học quyền bổ sung dữ kiện nguồn hoặc quyết định nghiệp vụ thực tế.

## 8. Sơ đồ lập luận của phiếu nghiệm thu

```mermaid
flowchart TD
    A["Câu hỏi nghiệm thu trên bảng tĩnh"] --> B["Xác định phạm vi và vai trò từng trường"]
    B --> C{"Đủ trường cần cho câu hỏi?"}
    C -->|Chưa đủ| D["Ghi trường thiếu và giới hạn kết luận"]
    C -->|Đủ| E["Đối chiếu bằng nhau hoặc phép tính đã cho"]
    E --> F{"Khớp kết quả mong đợi?"}
    F -->|Có| G["Đạt đối với tiêu chí đang xét"]
    F -->|Không| H["Không đạt, chỉ rõ trường không khớp"]
    D --> I["Giữ nguyên dữ kiện nguồn"]
    G --> I
    H --> I
```

Sơ đồ là trình tự suy luận của bài tập, không phải quy trình giao dịch. Khi thiếu trường định danh để phân loại dòng hiển thị, vẫn có thể hoàn thành một kiểm tra số học khác nếu kiểm tra đó có đủ đầu vào. Mỗi kết luận phải đứng cạnh điều kiện của chính nó.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân hoặc hệ quả trong bài | Cách sửa cụ thể trên phiếu |
|---|---|---|
| Dùng 200000 thay cho 180000 trên câu hỏi nhãn đảo DV3 | Lấy cơ sở trước giảm làm cơ sở sau giảm | Ghi cả hai vai trò; so nhãn đảo với 180000 |
| Chỉ ghi “DV3 đạt” | Không rõ đạt số học hay đạt quan hệ nguồn | Ghi “đạt kiểm tra khớp số học của nhãn đảo” |
| Gọi 450000 là độ lớn thay đổi toàn dãy LK7 | Nhầm đoạn thứ hai với toàn dãy | Ghi rõ hai đầu mút của từng phép trừ |
| Gộp hai thành phần B thành một dòng rồi bỏ nguồn | Không truy được 350000 được hình thành từ đâu | Giữ 200000 và 150000 riêng, tổng là cột bổ sung |
| Đồng nhất C với LK2 vì đều có 100000 | Trộn hai phạm vi độc lập | Giữ nhãn C trong LK7 và loại LK2 khỏi phép cộng |
| Dùng 10% của DV3 cho LK7 | Áp dụng quy tắc ngoài phạm vi | Chỉ gắn quy tắc với câu hỏi DV3 |
| Đếm số lần xuất hiện của một số làm số lượng bản ghi | Nhầm hiển thị với danh tính | Yêu cầu bằng chứng định danh và phiên bản phù hợp |
| Tự thêm dấu âm vào nhãn đảo | Áp quy ước chiều chưa có trong nguồn | Giữ độ lớn đã cho; nêu thiếu quy ước nếu cần |
| Diễn giải số điểm thành tiền hoặc quyền lợi | Vượt phạm vi mô phỏng | Luôn ghi đơn vị điểm không quy đổi và giới hạn kết luận |

## Bài thực hành

Chỉ dùng dữ kiện tại mục 3. Không thêm dữ kiện, không sửa bảng nguồn và không hợp nhất hai phạm vi.

### Bài tập 1: Chọn đúng giá trị DV3

Một phiếu nháp đối chiếu nhãn đảo DV3 với giá trị cơ sở 200000.

Hãy ghi:

1. Giá trị nào mới đúng vai trò để đối chiếu?
2. Phép tính từ cơ sở tới giá trị đó.
3. Mức chênh lệch số học giữa hai giá trị.
4. Một câu kết luận không vượt dữ kiện nguồn.

### Bài tập 2: Đọc dãy LK7

Lập ba hàng nghiệm thu cho hai đoạn và toàn dãy. Mỗi hàng phải có hai đầu mút, phép trừ, kết quả có dấu và mô tả phạm vi.

Giải thích vì sao độ lớn 450000 không thể thay cho độ lớn thay đổi của toàn dãy.

### Bài tập 3: Thành phần và dữ kiện ngoài phạm vi

Lập bảng giữ riêng hai thành phần B, phần C và dữ kiện LK2 cũ. Chỉ rõ:

- Dòng nào tham gia phép cộng đối chiếu với đoạn thứ hai LK7.
- Dòng nào bị loại vì ngoài phạm vi.
- Một thông tin còn thiếu nếu muốn nghiệm thu quan hệ định danh giữa thành phần và bản ghi nguồn.

### Bài tập 4: Thiết kế phiếu khi thiếu trường định danh

Một bản trình bày chỉ cho biết có hai dòng cùng số 180000 và cùng nhãn DV3, chưa cung cấp định danh bản ghi, phiên bản hay quan hệ nguồn.

Hãy thiết kế phiếu hai hàng cho hai câu hỏi riêng. Mỗi hàng có câu hỏi, trường đã biết, trường còn thiếu nếu có, kết luận được phép và giới hạn của kết luận.

1. Hai số hiển thị có bằng nhau không?
2. Đó là một bản ghi hiển thị hai lần hay hai bản ghi riêng?

Không tự bổ sung định danh để buộc câu hỏi thứ hai có đáp án.

### Phần tự đối chiếu

<details>
<summary>Mở sau khi hoàn thành phiếu</summary>

**Bài 1**

- Dùng 180000, là giá trị sau giảm, để đối chiếu nhãn đảo DV3.
- Phần giảm là 200000 × 10% = 20000; sau giảm là 200000 − 20000 = 180000.
- Chênh lệch giữa cơ sở và sau giảm là 20000 điểm.
- Câu phù hợp: “Nhãn đảo 180000 khớp giá trị sau giảm 180000 về số học trong phạm vi DV3; chưa có đủ trường để nghiệm thu đầy đủ danh tính và quan hệ nguồn của bản ghi đảo.”

**Bài 2**

- Đầu dãy tới giữa dãy: 600000 − 900000 = -300000.
- Giữa dãy tới cuối dãy: 150000 − 600000 = -450000.
- Đầu dãy tới cuối dãy: 150000 − 900000 = -750000.
- 450000 chỉ là độ lớn đoạn thứ hai; toàn dãy có độ lớn 750000. Hai đoạn cộng có dấu bằng -750000.

**Bài 3**

- B gồm 200000 và 150000, tổng 350000; C là 100000.
- Tổng B và C là 450000, khớp độ lớn đoạn thứ hai.
- LK2 cũ 100000 không tham gia LK7.
- Cần bằng chứng nguồn xác lập định danh và quan hệ của các thành phần với bản ghi liên quan. Trùng tổng chưa thay thế được bằng chứng này.

**Bài 4**

| Câu hỏi | Trường đã biết | Trường còn thiếu cho câu hỏi | Kết luận và giới hạn |
|---|---|---|---|
| Hai số có bằng nhau không? | Hai dòng DV3 cùng 180000 điểm | Không thiếu cho phép bằng nhau này | 180000 = 180000; chỉ đạt số học |
| Một bản ghi lặp hay hai bản ghi riêng? | Nhãn DV3 và số hiển thị bằng nhau | Định danh bản ghi, phiên bản và quan hệ nguồn để xác nhận danh tính trong đúng phạm vi | Chưa đủ dữ kiện; không tự phân loại, cộng hai dòng hay xóa dòng nguồn |

Hai hàng cần kết luận khác nhau vì bằng chứng đủ cho phép so số chưa đủ để đếm danh tính bản ghi.

</details>

## Câu hỏi tự kiểm tra

1. “Đạt tiêu chí số học” khác “đủ chứng cứ cho toàn bộ câu hỏi về bản ghi” như thế nào?
2. Vì sao không tự gắn dấu âm cho một nhãn đảo chỉ được cho dưới dạng độ lớn dương?
3. Chênh lệch có dấu và độ lớn chênh lệch trả lời hai loại câu hỏi nào? Có nên bỏ dấu ngay từ đầu không?
4. Một giá trị của B trùng số với cơ sở DV3 có làm quy tắc 10% áp dụng cho B không? Vì sao?
5. Khi giảng viên bổ sung trường nguồn còn thiếu, phiếu nên phân biệt dữ kiện ban đầu với dữ kiện bổ sung như thế nào?
6. Nếu nguồn xác nhận cùng định danh bản ghi, cùng phạm vi và cùng phiên bản ở hai vị trí trình bày, nên phân biệt số lần hiển thị với số bản ghi được tham chiếu ra sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Đạt số học** là khớp một phép tính hoặc phép bằng nhau với đầu vào đã đủ cho phép kiểm tra đó. **Đủ chứng cứ cho câu hỏi bản ghi** còn đòi các trường định danh và quan hệ nguồn phù hợp; kết quả thứ nhất không thay thế kết quả thứ hai.
2. Nhãn dương đang cung cấp độ lớn, chưa cung cấp quy ước chiều. Tự thêm dấu âm làm thay đổi ý nghĩa nguồn; phải giữ giá trị đã cho và ghi thiếu quy ước nếu câu hỏi cần dấu.
3. Chênh lệch có dấu mô tả chiều và mức khác biệt theo thứ tự hai đầu mút; độ lớn chỉ mô tả mức khác biệt. Giữ dấu trong phép trừ và kiểm tra cộng từng đoạn, chỉ lấy độ lớn khi câu hỏi yêu cầu để không mất thông tin chiều.
4. **Không.** Quy tắc được cung cấp riêng cho DV3, còn B thuộc LK7. Trùng số không tạo quan hệ nguồn hoặc mở rộng phạm vi của quy tắc.
5. Giữ lớp dữ kiện ban đầu nguyên trạng và ghi riêng phần bổ sung cùng nguồn cung cấp, phiên bản nếu có. Kết luận cập nhật phải chỉ rõ phần bổ sung đã giúp trả lời câu hỏi nào; không làm như trường đó vốn đã hiện diện.
6. Có hai lần hiển thị nhưng cùng một bản ghi được tham chiếu theo bằng chứng đã nêu. Không đếm thành hai bản ghi riêng và không cộng điểm theo số lần xuất hiện; kết luận này dựa vào định danh cùng ngữ cảnh, không dựa vào số điểm.

</details>

## Checklist trước khi xuất bản

- [ ] Tiêu chí nghiệm thu nói rõ đang kiểm tra số học, danh tính hay quan hệ nguồn.
- [ ] Mỗi phép tính chỉ sử dụng một phạm vi, không cộng DV3 với LK7 hoặc LK2.
- [ ] DV3 giữ riêng cơ sở 200000, phần giảm 20000 và sau giảm 180000.
- [ ] Nhãn đảo DV3 được so với 180000, không so với 200000.
- [ ] LK7 giữ đúng dãy 900000 → 600000 → 150000 và hai chênh lệch -300000, -450000.
- [ ] Chênh lệch toàn dãy -750000 được phân biệt với đoạn thứ hai -450000.
- [ ] B vẫn còn hai thành phần 200000 và 150000; C 100000 vẫn riêng.
- [ ] LK2 cũ 100000 được ghi ngoài phạm vi LK7.
- [ ] Không suy ra hiển thị lặp hoặc bản ghi đảo chỉ từ việc các số bằng nhau.
- [ ] Trường chưa biết được ghi rõ, dữ kiện nguồn giữ nguyên và đơn vị luôn là điểm mô phỏng không quy đổi.

Một phiếu tốt cho phép người đọc kiểm tra lại từng kết luận bằng đúng trường nguồn. Khi trường chưa đủ, kết quả đúng là nêu chính xác phần chưa thể nghiệm thu, không phải đoán một trạng thái hay một nghiệp vụ cho trọn câu chuyện.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu khái niệm định danh, tham chiếu và dấu vết nguồn khi thiết kế phiếu dữ liệu thực hành. Bộ số và quy tắc số học của bài do giảng viên cung cấp, không phải quy định tài chính từ các chuẩn này; bài không yêu cầu triển khai hệ thống hay thao tác dữ liệu thực tế.

1. [HL7 FHIR R4 — Base Resource Definitions, Resource Identity](https://hl7.org/fhir/R4/resource.html): Tra cứu cách phân biệt danh tính tài nguyên với nội dung và phiên bản; hỗ trợ đặt câu hỏi vì sao hai giá trị bằng nhau chưa chứng minh cùng bản ghi.
2. [HL7 FHIR R4 — Resource References](https://hl7.org/fhir/R4/references.html): Tra cứu các trường tham chiếu, định danh và văn bản hiển thị; hỗ trợ giữ riêng chứng cứ quan hệ nguồn với nhãn mà người học nhìn thấy.
3. [W3C — PROV-DM: The PROV Data Model](https://www.w3.org/TR/prov-dm/): Tra cứu khái niệm thực thể, quan hệ dẫn xuất và tác nhân trong dấu vết nguồn; hỗ trợ tách dữ kiện giảng viên cung cấp khỏi kết quả đối chiếu của người học.
