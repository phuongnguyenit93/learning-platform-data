# Kiểm thử tổ hợp quyết định và tác động của dữ liệu đầu vào

Một mô hình có thể xử lý đúng từng đầu vào khi thử riêng nhưng sai khi các điều kiện kết hợp. Ví dụ, ngưỡng tiền đúng, trạng thái chứng từ đúng và cơ chế phiên bản có vẻ đúng; nhưng khi phiếu đúng 20 triệu dùng kết quả chứng từ của bản cũ, hệ thống vẫn tạo cấp duyệt.

BA cần xác định các yếu tố đầu vào, miền giá trị, ràng buộc giữa chúng và kết quả mong đợi của từng tổ hợp. Kiểm thử tổ hợp giúp lựa chọn các ca có mục tiêu; phân tích tác động đầu vào giúp hiểu yếu tố nào phải làm đổi kết quả và yếu tố nào không được làm đổi nghĩa quyết định.

Bài học sử dụng duyệt phiếu đề nghị chi. Các mã trạng thái, cơ chế kiểm tra phiên bản và bộ ca là quy ước thực hành. Bài chưa chạy engine DMN hoặc một hệ thống thực tế; các kết quả là **đáp án kỳ vọng để đối chiếu**, không phải báo cáo các ca đã PASS.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt kiểm thử từng quyết định với kiểm thử chuỗi quyết định.
- Chia đầu vào thành các lớp có ý nghĩa và giá trị biên.
- Xác định tổ hợp hợp lệ, tổ hợp ngoài hợp đồng và dữ liệu mâu thuẫn.
- Tính quy mô không gian tổ hợp đã chọn.
- Hiểu ý nghĩa và giới hạn của pairwise.
- Dùng các ca bắt buộc theo rủi ro bên cạnh bộ ca tổ hợp.
- Phân tích tác động khi thay từng đầu vào hoặc thay nhiều yếu tố.
- Ghi đáp án, bằng chứng và phạm vi bao phủ đúng nghĩa.
- Giữ đúng đơn vị phiếu và phép đo khi đọc kết quả vận hành.

## 2. Câu hỏi cần kiểm tra trong mạng quyết định

Mạng minh họa có các phần:

| Thành phần | Câu hỏi | Kết quả |
|---|---|---|
| D-AMOUNT | Số tiền đầu vào có nguyên dương không? | Hợp lệ/không hợp lệ/chưa giải nghĩa được |
| D-READY | Đã có kết quả đầu vào phù hợp cho lần gửi hiện tại chưa? | Sẵn sàng/bổ sung/làm rõ hoặc xác nhận lại |
| D-TIER | Khi đã sẵn sàng, cấp nào phải xem xét? | Trưởng bộ phận/giám đốc |
| Quy trình sử dụng | Kết quả có tạo đúng phân công và được thực hiện đúng không? | Các sự kiện và hành vi thực tế |

Kiểm tra D-TIER riêng trên dữ liệu đủ điều kiện chưa kiểm tra D-READY. Kiểm tra mạng trả giám đốc cũng chưa chứng minh công việc đã đến đúng người hoặc có quyết định chấp thuận khoản chi.

Một tổ hợp đầu vào cần được lần qua các kết quả trung gian, không chỉ so đầu ra cuối. Nếu đầu ra cuối đúng nhưng dùng kết quả kiểm tra bản cũ, khả năng truy vết vẫn có vấn đề.

## 3. Căn cứ và giả định

### 3.1. Quy tắc bắt buộc

1. Trước tiên kiểm tra số tiền là số nguyên dương. Số 0, âm và có phần thập phân không hợp lệ. Không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Bài chưa cung cấp danh mục chứng từ, SLA, cơ chế ủy quyền hoặc chính sách tự duyệt. Không tự thêm các nội dung đó vào một tổ hợp rồi coi là trường hợp được phép.

### 3.2. Hợp đồng dữ liệu thực hành

Bài thêm các giả định để kiểm tra tính nhất quán phiên bản:

- Phiếu có mã và phiên bản/lần gửi.
- Kết quả chứng từ có tham chiếu phiên bản đã được kiểm tra.
- Chỉ dùng kết quả đó làm căn cứ khi nó được liên kết với lần gửi hiện tại.
- Nếu chưa chứng minh kết quả thuộc bản hiện tại, chuyển làm rõ/xác nhận lại trước chọn cấp.
- Không có cơ chế kế thừa hiệu lực kiểm tra bản cũ nào khác được cung cấp.

Đây là lựa chọn hợp đồng để không dùng nhầm bằng chứng, chưa phải chính sách bắt buộc mọi tổ chức phải dùng đúng một cách đánh số phiên bản.

Người đề nghị sửa/bổ sung, kế toán xác nhận đầu vào và hệ thống hỗ trợ đánh giá là giả định tổ chức. Sau gửi lại, kiểm tra số tiền hiện tại trước, rồi xác nhận chứng từ và cấp khi đủ điều kiện.

### 3.3. Đáp án phải lấy từ căn cứ

Nếu bản đang chạy trả giám đốc cho hồ sơ thiếu, không chép kết quả đó vào cột mong đợi. Nếu chưa có quy tắc cho một ngoại lệ, ghi câu hỏi cần xác nhận.

Bộ sinh tổ hợp có thể chọn dữ liệu, nhưng không tự xác nhận kết quả nghiệp vụ đúng của dữ liệu đó.

## 4. Chọn yếu tố đầu vào và lớp giá trị

### 4.1. Yếu tố có thể ảnh hưởng quyết định

| Yếu tố | Lớp/giá trị minh họa | Vì sao cần xét |
|---|---|---|
| Số tiền số học | Âm, 0, thập phân, nguyên dương dưới ngưỡng, đúng ngưỡng, trên ngưỡng | Kiểm tra hợp lệ và ranh giới cấp |
| Kết quả chứng từ | DU, THIEU, CHUA_XAC_NHAN | Đủ điều kiện, bổ sung hay làm rõ |
| Liên kết phiên bản chứng từ | HIEN_TAI, BAN_KHAC | Tránh dùng kết quả không cùng phạm vi |
| Kiểu dữ liệu nhận | number, string, null hoặc thiếu tên | Kiểm tra hợp đồng trước tính toán |
| Lịch sử gửi lại | Lần đầu, bản gửi lại có thay đổi | Phát hiện dùng kết quả cũ |
| Phiên bản logic | Bản cụ thể được áp dụng | Tái hiện và đánh giá tác động thay đổi |

Không đưa mọi yếu tố vào một bảng tích chéo ngay lập tức. Một số yếu tố có quan hệ: khi amountVnd là null, nó không đồng thời có giá trị số “đúng 20 triệu”.

Tách miền logic số khỏi các ca sai kiểu để tránh tạo những dòng không có nghĩa.

### 4.2. Dữ liệu cần cho truy vết nhưng không đổi cấp

Mã phiếu hoặc mã lần đánh giá cần để liên kết. Trong phạm vi bài, chúng không phải căn cứ thay ngưỡng.

Nếu chỉ đổi mã phiếu, giữ nguyên số tiền, trạng thái và điều kiện, kết quả vai trò không được tự đổi. Các trường nhận biết trong dấu vết vẫn phải đổi đúng theo ca mới.

Không bỏ mã khỏi dữ liệu thực thi chỉ vì nó không ảnh hưởng công thức. Phân tích tác động logic và khả năng truy vết là hai câu hỏi khác nhau.

### 4.3. Chọn giá trị đại diện và biên

Bộ số tiền đại diện:

```text
-1
0
19500000.5
1
19999999
20000000
20000001
```

Ba giá trị cuối kiểm tra ngay dưới, đúng và ngay trên ngưỡng. Giá trị 1 kiểm tra số nguyên dương nhỏ nhất theo dữ kiện; bài không có mức tối thiểu khác.

Một lớp có đại diện không có nghĩa mọi giá trị trong lớp đã được thử. Cần xem logic tổng quát và bổ sung giá trị nếu có lý do về kiểu, biên hoặc nguồn dữ liệu.

## 5. Không gian tổ hợp và ràng buộc

### 5.1. Một không gian có thể tính rõ

Chọn ba yếu tố cho lõi số học:

- 7 giá trị số tiền ở mục 4.3.
- 3 trạng thái chứng từ.
- 2 trạng thái liên kết phiên bản.

Tích số là:

```text
7 × 3 × 2 = 42 tổ hợp dữ liệu mẫu
```

Đây là 42 tổ hợp của **mô hình đầu vào đã rời rạc hóa**, chưa phải mọi dữ liệu có thể nhận trong thực tế. Nó chưa gồm kiểu string/null, lịch sử nhiều lần gửi hoặc phiên bản logic khác.

Với phạm vi nhỏ này, có thể chọn kiểm tra đầy đủ 42 ca nếu môi trường và chi phí phù hợp. Không cần dùng pairwise chỉ vì tên phương pháp nghe nâng cao hơn.

### 5.2. Tổ hợp dữ liệu không phải trình tự thực hiện

Một dòng số tiền 0 cùng một giá trị documentStatus chỉ là dữ liệu sẵn trong fixture. Nó không cho phép quy trình kiểm tra chứng từ trước.

Kỳ vọng của mọi tổ hợp số tiền không hợp lệ là dừng chọn cấp từ bước số tiền. Không cần đánh giá giá trị chứng từ để quyết định hướng đó.

Nếu bằng chứng nói “đã chọn giám đốc trước khi kiểm tra số tiền”, đó là một ca thứ tự sự kiện ngoài ma trận tĩnh, cần kiểm tra riêng.

### 5.3. Đừng loại ca lỗi bằng ràng buộc quá rộng

Có thể cần loại một tổ hợp không thể biểu diễn, như một trường vừa null vừa là số 20 triệu.

Nhưng không loại “số tiền 0 với dữ liệu chứng từ DU” chỉ vì người thiết kế tin rằng đầu vào không hợp lệ sẽ không bao giờ đến. Đó có thể là ca âm tính cần dùng để kiểm tra hàng rào.

Phân biệt:

| Loại | Cách xử lý |
|---|---|
| Không thể biểu diễn theo cấu trúc | Sửa mô hình yếu tố hoặc loại có lý do |
| Ngoài hợp đồng nhưng có thể nhận từ nguồn | Giữ thành ca kiểm tra hợp đồng |
| Trạng thái trái điều kiện quy trình | Giữ để kiểm tra phát hiện/chặn, không coi hợp lệ |
| Tổ hợp ít gặp | Chưa đủ lý do loại |
| Tổ hợp hợp lệ | Có đáp án nghiệp vụ rõ |

## 6. Viết đáp án tuần tự cho tổ hợp

Theo giả định của bài:

1. Kiểm tra kiểu/hợp đồng số tiền.
2. Với giá trị số, kiểm tra nguyên dương.
3. Nếu không hợp lệ, chưa chọn cấp.
4. Nếu số tiền hợp lệ nhưng kết quả chứng từ không thuộc bản hiện tại, cần xác nhận lại trước khi dùng.
5. Nếu đúng bản và THIEU, bổ sung.
6. Nếu đúng bản và CHUA_XAC_NHAN, làm rõ.
7. Nếu đúng bản và DU, mới xác định cấp theo ngưỡng.

Các mã kết quả đề xuất:

| Mã | Ý nghĩa |
|---|---|
| LOI_HOP_DONG_SO_TIEN | Dữ liệu chưa đúng hợp đồng kiểu/định dạng |
| SO_TIEN_KHONG_HOP_LE | Đã là giá trị số nhưng không nguyên dương |
| CAN_XAC_NHAN_LAI_CHUNG_TU | Chưa có kết quả phù hợp phiên bản hiện tại |
| CAN_BO_SUNG | Chứng từ hiện tại được xác nhận thiếu |
| CAN_LAM_RO_CHUNG_TU | Kết quả chứng từ hiện tại chưa xác nhận |
| CHUYEN_TRUONG_BO_PHAN | Đủ điều kiện, dưới 20 triệu |
| CHUYEN_GIAM_DOC | Đủ điều kiện, từ 20 triệu |

Mã lỗi hợp đồng và cách xác nhận lại là lựa chọn thiết kế. Các quy tắc bắt buộc vẫn là kiểm tra số tiền trước, đủ chứng từ trước chọn cấp, đúng ngưỡng.

Không diễn đạt hai mã chuyển xem xét thành “đã chấp thuận”. Không tự tạo một cấp cho các mã còn lại.

### 6.1. Tóm tắt 42 tổ hợp bằng các vùng có cùng đáp án

| Số tiền | Phiên bản chứng từ | Trạng thái chứng từ | Kết quả |
|---|---|---|---|
| Âm, 0, thập phân | Bất kỳ dữ liệu fixture | Bất kỳ dữ liệu fixture | Số tiền không hợp lệ; chưa chọn cấp |
| Nguyên dương | Bản khác | DU/THIEU/CHUA_XAC_NHAN | Xác nhận lại chứng từ, chưa chọn cấp |
| Nguyên dương | Hiện tại | THIEU | Bổ sung, chưa chọn cấp |
| Nguyên dương | Hiện tại | CHUA_XAC_NHAN | Làm rõ, chưa chọn cấp |
| Nguyên dương dưới 20 triệu | Hiện tại | DU | Trưởng bộ phận |
| Nguyên dương từ 20 triệu | Hiện tại | DU | Giám đốc |

Từ bảng vùng, có thể tạo đáp án từng ca mà không cần viết lại toàn bộ căn cứ 42 lần. Mỗi vùng vẫn phải truy được về dữ kiện hoặc giả định đã ghi.

## 7. Pairwise: bao phủ các cặp, chưa bao phủ mọi tổ hợp

Kiểm thử tổ hợp thường chọn các ca để bao phủ tương tác giữa một số lượng yếu tố. Pairwise tập trung mọi cặp giá trị của các yếu tố trong mô hình. Nó không bảo đảm phát hiện lỗi chỉ xuất hiện khi ba hoặc nhiều yếu tố cùng kết hợp. [NIST SP 800-142 về kiểm thử tổ hợp](https://csrc.nist.gov/pubs/sp/800/142/final), [NIST về giới hạn của pairwise](https://csrc.nist.gov/projects/automated-combinatorial-testing-for-software/software-testing-methodology/dos-and-don-ts-of-testing).

### 7.1. Ví dụ nhỏ có thể kiểm tra bằng tay

Thu gọn riêng một bài minh họa, không phải bộ pairwise cho toàn bộ 42 tổ hợp:

- A: dưới ngưỡng = 19 triệu hoặc đúng ngưỡng = 20 triệu.
- D: chứng từ THIEU hoặc DU.
- V: kết quả thuộc HIEN_TAI hoặc BAN_KHAC.

Có 2 × 2 × 2 = 8 tổ hợp. Chọn bốn ca:

| Mã | A — số tiền | D — chứng từ | V — phiên bản | Đáp án theo giả định |
|---|---|---|---|---|
| P1 | 19 triệu | THIEU | HIEN_TAI | Bổ sung |
| P2 | 19 triệu | DU | BAN_KHAC | Xác nhận lại |
| P3 | 20 triệu | THIEU | BAN_KHAC | Xác nhận lại |
| P4 | 20 triệu | DU | HIEN_TAI | Giám đốc |

Kiểm tra từng cặp:

- A–D có đủ bốn tổ hợp giá trị.
- A–V có đủ bốn tổ hợp.
- D–V có đủ bốn tổ hợp.

Bốn ca bao phủ pairwise cho **ba yếu tố nhị phân đã chọn**. Không được gọi nó là đã bao phủ pairwise mọi loại số tiền, trạng thái chưa xác nhận hoặc ca sai kiểu ở bộ lớn.

### 7.2. Một lỗi ba yếu tố có thể bị bỏ sót

Giả sử một lỗi chỉ xảy ra với:

```text
Số tiền = đúng 20 triệu
và chứng từ = DU
và kết quả thuộc BAN_KHAC
```

Nếu cơ chế dùng nhầm kết quả cũ để chọn giám đốc trong đúng tổ hợp đó, bốn ca P1–P4 chưa kiểm tra được. Mỗi cặp đã có, nhưng bộ ba này chưa có.

Cần thêm ca đúng 20 triệu + DU + BAN_KHAC, kỳ vọng xác nhận lại và chưa chọn cấp.

Đây là lỗi giả lập để giải thích độ bao phủ, không phải báo cáo lỗi đã được tìm bằng engine.

### 7.3. Chọn độ bao phủ theo logic và rủi ro

Nên giữ các ca bắt buộc:

- Biên nghiệp vụ quan trọng.
- Tổ hợp đã gây sai lệch.
- Điều kiện cần nhiều yếu tố cùng đúng.
- Dữ liệu không hợp lệ và chưa xác nhận.
- Phiên bản hoặc ánh xạ có nguy cơ dùng sai.
- Trình tự gửi lại và tái đánh giá.

Có thể dùng công cụ sinh tổ hợp nếu quy mô lớn, nhưng phải kiểm tra mô hình đầu vào, ràng buộc, mức bao phủ và đáp án. “Sinh tự động” không chứng minh ca có nghĩa hoặc nghiệp vụ đã được xác nhận.

## 8. Thay từng đầu vào để phân tích tác động

Chọn ca nền:

```text
Số tiền = 19.999.999 đồng
Chứng từ = DU
Phiên bản = HIEN_TAI
Kết quả = Trưởng bộ phận
```

Thay một yếu tố, giữ phần còn lại:

| Thay đổi | Kết quả mong đợi | Điều đang được kiểm tra |
|---|---|---|
| Số tiền thành 20.000.000 | Giám đốc | Biên ngưỡng |
| Số tiền thành 19.000.000 | Vẫn trưởng bộ phận | Cùng vùng hợp lệ không đổi cấp |
| Số tiền thành 0 | Không hợp lệ, chưa cấp | Miền số tiền |
| Chứng từ thành THIEU | Bổ sung, chưa cấp | Điều kiện chứng từ |
| Chứng từ thành CHUA_XAC_NHAN | Làm rõ, chưa cấp | Không suy chưa biết thành đủ |
| Phiên bản thành BAN_KHAC | Xác nhận lại, chưa cấp | Tính nhất quán dữ liệu |
| Chỉ đổi mã phiếu | Vai trò nghiệp vụ không đổi | Mã nhận biết không tự đổi ngưỡng |

Cách này giúp định vị một yếu tố, nhưng chưa đủ cho tương tác nhiều yếu tố. Ví dụ lỗi bộ ba ở mục 7.2 có thể chỉ xuất hiện sau khi đổi cả số tiền và phiên bản từ ca nền.

### 8.1. Quan hệ kết quả có thể kiểm tra

Khi giữ đủ điều kiện và đúng bản:

- Thay số tiền giữa các giá trị nguyên dương dưới ngưỡng phải giữ trưởng bộ phận.
- Từ đúng ngưỡng trở lên vẫn giữ giám đốc.
- Chuyển từ dưới sang đúng ngưỡng phải đổi cấp theo căn cứ.
- Chuyển chứng từ DU thành THIEU phải ngừng chọn cấp.
- Đổi mã nhận biết không tự đổi vai trò, nhưng dấu vết phải gắn đúng mã mới.

Đây là các quan hệ có phạm vi. Không áp dụng câu “tăng số tiền không đổi cấp” khi đi qua ngưỡng, hoặc áp dụng so sánh cấp cho phiếu chưa đủ điều kiện.

Một quan hệ đúng bổ trợ đáp án từng ca, chưa thay thế việc xác nhận logic nguồn.

### 8.2. Tác động dữ liệu không chỉ là giá trị số

Hai số giống nhau có thể có nghĩa khác nếu một nguồn tính theo đồng, nguồn khác theo triệu đồng. Hai mã DU giống nhau có thể thuộc phiên bản khác.

Kiểm thử cần cả giá trị và metadata đủ để hiểu nghĩa. Không đổi đơn vị hoặc gán lại phiên bản để làm đầu ra khớp mà không sửa nguồn dữ liệu thật.

## 9. Kiểm thử tổ hợp quyết định theo tầng

### 9.1. Tầng từng decision

| Phần | Ca trọng tâm |
|---|---|
| D-AMOUNT | Số nguyên dương, 0, âm, thập phân; kiểu sai tách riêng |
| D-READY | DU/THIEU/CHUA_XAC_NHAN, đúng bản/bản khác, kết quả tiền |
| D-TIER | Dưới, đúng, trên ngưỡng, chỉ trên đầu vào đủ điều kiện |

D-TIER trả đúng cho mọi số đã đủ điều kiện chưa chứng minh D-READY bảo vệ điều kiện.

### 9.2. Tầng mạng

Kiểm tra các kết quả trung gian được dùng đúng:

- D-READY chưa sẵn sàng thì chưa có vai trò từ phần chọn cấp.
- Số tiền đã xác thực và kết quả chứng từ cùng phiếu/lần gửi.
- Đầu ra không hợp lệ không bị đổi ngầm thành giám đốc.
- Các decision không tự đọc những bản dữ liệu khác nhau không có liên kết.

Cần quan sát cả đầu vào và kết quả con. Chỉ nhìn role cuối có thể bỏ sót cách kết quả được tạo.

### 9.3. Tầng sử dụng trong quy trình

Kiểm tra:

- Sự kiện gọi xảy ra sau kết quả đủ điều kiện.
- Đầu ra giám đốc thật sự dẫn đến phân công giám đốc.
- Người thực tế ra quyết định có vai trò phù hợp.
- Sửa phân công giữ lịch sử lần đầu.
- Chưa rõ kết quả không tạo công việc trùng tùy ý.

Các yếu tố này không tự là input của mọi bảng DMN. Chúng thuộc kịch bản liên kết hoặc vận hành.

Không biến một ca trên giấy thành bằng chứng thời điểm thực tế. Cần dấu vết từ phần triển khai để kết luận thứ tự đã xảy ra.

## 10. Ca theo chuỗi thời gian không thể thay bằng ma trận tĩnh

### 10.1. Sửa số tiền trước phân công

Một kịch bản giả lập:

1. Phiếu bản 1 có 19 triệu và đủ chứng từ.
2. Trước phân công, người đề nghị gửi bản 2 có 20 triệu.
3. Theo giả định bài, bản 2 được kiểm tra lại đầy đủ.
4. Chỉ sau đủ điều kiện của bản 2 mới chọn giám đốc.

Kết quả 19 triệu và 20 triệu riêng đều đúng chưa chứng minh hệ thống không dùng lại vai trò của bản 1 cho bản 2.

Cần ca có lịch sử và định danh hai lần đánh giá. Bài không tự cho quyền sửa sau khi đã quyết định.

### 10.2. Bổ sung chứng từ

1. Phiếu 20 triệu, chứng từ thiếu.
2. Chưa có cấp được chọn.
3. Bản bổ sung được tiếp nhận và kiểm tra lại.
4. Khi đủ điều kiện mới chọn giám đốc.

Nếu công cụ đã tính giám đốc ở bước 1 rồi chỉ đợi bước 3 để tạo phân công, hành vi vẫn không đáp ứng bổ sung trước chọn cấp.

### 10.3. Kết quả quyết định đến muộn

Giả định một thành phần trả kết quả cho bản 1 sau khi quy trình đã chuyển sang bản 2. Cần đối chiếu mã phiếu, phiên bản và mã lần đánh giá, không dùng kết quả đến sau như thể luôn mới hơn về nghiệp vụ.

Thứ tự nhận phản hồi khác thứ tự phiên bản được áp dụng. Cách xử lý cụ thể cần được đặc tả trong liên kết giải pháp.

## 11. Dữ liệu sai và mâu thuẫn phải được kiểm tra riêng

| Ca | Câu hỏi cần kiểm tra |
|---|---|
| amountVnd là chuỗi | Nguồn có hợp đồng chuyển đổi rõ không? |
| amountVnd null/thiếu | Có phát hiện chưa có dữ liệu trước tính toán không? |
| Cờ tiền HOP_LE nhưng số gốc là thập phân | Kết quả kiểm tra có bị làm sai hoặc ghép nhầm không? |
| DU của bản cũ gắn với số tiền mới | Có ngăn dùng bằng chứng sai phạm vi không? |
| Vai trò đầu ra ngoài tập được hiểu | Có giữ lỗi/làm rõ thay vì mặc định không? |
| Cùng mã lần đánh giá, đầu vào khác nhau | Có dữ liệu mâu thuẫn cần truy nguyên không? |

Không tự coi các dữ liệu đó là tổ hợp hợp lệ để buộc bảng trả một cấp. Mục tiêu có thể là kiểm tra hợp đồng phát hiện và giữ trạng thái chưa rõ.

Nếu không có căn cứ xử lý, ghi chưa kết luận cùng câu hỏi cần xác nhận. Không dùng null, false hoặc 0 như những giá trị thay thế có cùng nghĩa.

Mâu thuẫn giữa cờ và dữ liệu có thể đến từ hiện thực, mapping hoặc phiên bản, chưa tự chứng minh người dùng cố ý làm sai.

## 12. Ghi đáp án và độ bao phủ đúng nghĩa

### 12.1. Hồ sơ một ca

| Trường | Nội dung |
|---|---|
| Mã ca | Nhận biết ổn định |
| Mục tiêu | Biên, tổ hợp, ca âm tính hoặc liên kết |
| Yếu tố và giá trị | Có cả kiểu, đơn vị, phiên bản |
| Điều kiện trước | Trạng thái quy trình được giả lập |
| Kết quả trung gian mong đợi | Tiền, sẵn sàng, cấp nếu có |
| Đầu ra cuối mong đợi | Hướng xử lý đúng phạm vi |
| Căn cứ | Quy tắc bắt buộc hoặc giả định có nhãn |
| Môi trường/phiên bản | Mô hình và engine khi thực sự chạy |
| Quan sát/chẩn đoán | Giữ nguyên kết quả thực tế |
| Kết luận | Đạt trong phạm vi, sai lệch, chưa kết luận, chưa chạy |

Các ca trong bài hiện là chưa chạy. Đáp án tự đối chiếu không phải kết quả engine.

### 12.2. Không trộn các loại độ bao phủ

| Loại bao phủ | Điều nói được |
|---|---|
| Giá trị đại diện | Các lớp đầu vào nào đã có ca |
| Giá trị biên | Các điểm dưới/đúng/trên nào đã xét |
| Rule | Rule nào có ca khớp/đóng góp theo policy |
| Tổ hợp cặp hoặc t yếu tố | Các bộ giá trị nào đã cùng xuất hiện |
| Chuỗi quyết định | Những đường kết quả trung gian nào đã được thử |
| Chuỗi thời gian | Những lần gửi lại/đến muộn nào đã được kiểm tra |
| Thực thi | Các ca nào thật sự đã chạy trong môi trường xác định |

Bốn ca pairwise không có nghĩa tám tổ hợp đều được chạy. Có ca cho mỗi rule không có nghĩa mọi tương tác đã được kiểm tra. Viết đủ ca trong bảng cũng chưa có nghĩa đã thực thi.

Nếu chưa đo được mức bao phủ, không tự ghi một tỷ lệ phần trăm. Nêu rõ phần đã xác nhận và phần còn thiếu.

## 13. Phân tích kết quả khác kỳ vọng

Một trình tự điều tra:

1. Xác nhận đầu vào thực nhận đúng ca.
2. Xác nhận kiểu, đơn vị và phiên bản.
3. Xem kết quả D-AMOUNT.
4. Xem kết quả D-READY và căn cứ chứng từ.
5. Xem dữ liệu thật vào D-TIER, rule khớp và đầu ra.
6. Xem ánh xạ phân công.
7. Xem vai trò người thực tế và lịch sử.

| Quan sát | Điểm cần điều tra trước |
|---|---|
| 20 triệu đủ/hiện tại trả trưởng bộ phận | Điều kiện ngưỡng, dữ liệu và phiên bản logic |
| 20 triệu DU/bản khác vẫn chọn giám đốc | Điều kiện phiên bản và D-READY |
| D-TIER trả giám đốc, việc đến trưởng bộ phận | Nơi dùng kết quả |
| Số thập phân được đổi thành số nguyên rồi qua | Cơ chế xác thực/biến đổi đầu vào |
| Một thay đổi mã phiếu làm đổi vai trò | Mapping hoặc phụ thuộc ngoài phạm vi |
| Null bị đổi thành một cấp mặc định | Hợp đồng và đường xử lý chưa rõ |

Không kết luận “DMN sai” cho mọi loại sai lệch. Một bảng có thể đúng nhưng dùng sai dữ liệu hoặc sai thời điểm.

Sau sửa, giữ ca gây lỗi và chạy lại các vùng trực tiếp liên quan. Nếu chỉ sửa một tổ hợp đặc biệt bằng rule mới, cần kiểm tra rule đó có giao với các rule khác hoặc che điều kiện trước không.

## 14. Đo vận hành sau kiểm thử

Kiểm thử tổ hợp đánh giá những ca được chọn. Vận hành cần chỉ số trên đơn vị nghiệp vụ và dữ liệu thật trong phạm vi.

Bài dùng:

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện là số tiền nguyên dương và chứng từ đủ tại lúc liên quan. Sửa cấp không xóa lỗi đầu. Phiếu chưa đủ điều kiện bị phân công là lỗi đầu vào riêng, không đưa vào mẫu số sai cấp. Mẫu số 0 thì chưa xác định.

Chưa bắt đầu tại chốt báo tuổi hàng đợi. Đã bắt đầu nhưng thiếu mốc báo thiếu dữ liệu. Không gán bằng 0 hoặc dùng mốc hoàn tất thay bắt đầu. Thời gian chuẩn bị/bổ sung ngoài hàng đợi cần đo riêng.

### Mẫu vận hành giả lập độc lập

Chốt 10:00, giờ lịch cùng ngày; số tiền và chứng từ là tại phân công đầu.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp đầu | Phân công | Bắt đầu |
|---|---:|---|---|---|---|
| M01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| M02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:25 |
| M03 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| M04 | 12.000.000 | Đủ | Trưởng bộ phận | 09:20 | Chưa bắt đầu |
| M05 | 21.000.000 | Đủ | Giám đốc | 09:30 | Đã bắt đầu, thiếu mốc |
| M06 | 20.000.000 | Thiếu | Giám đốc | 09:35 | Chưa bắt đầu |

M02 sửa sang giám đốc 09:15, chưa ai xem xét trước 09:25.

M01–M05 đủ điều kiện đã phân công, M02 sai đầu: tỷ lệ 20%. M06 là lỗi đầu vào riêng. Chờ tính được là 10, 20, 30 phút, trung bình 20 phút trên ba phiếu. M04 đang chờ tuổi 40 phút, M05 thiếu mốc.

Không lấy 42 ca dữ liệu mẫu hoặc bốn ca pairwise làm mẫu số của báo cáo này. Một phiếu gửi lại vẫn giữ cùng đơn vị phiếu; có thể đếm lượt riêng nhưng không tự nhân mẫu số.

Không có SLA được cung cấp, nên chưa kết luận đạt hoặc vi phạm cam kết từ các số phút.

## 15. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Xây mô hình yếu tố

Dùng bộ 7 giá trị số tiền, 3 trạng thái chứng từ và 2 trạng thái phiên bản:

1. Tính số tổ hợp.
2. Nêu những lớp dữ liệu chưa nằm trong không gian đó.
3. Viết quy tắc đáp án cho từng vùng thay vì liệt kê 42 dòng.
4. Nêu ca ngoài hợp đồng cần giữ để kiểm tra hàng rào.
5. Giải thích vì sao không thể gán một ô vừa null vừa “đúng 20 triệu”.

### Bài 2. Kiểm tra pairwise

Dùng P1–P4:

1. Liệt kê bốn cặp giá trị A–D, A–V và D–V.
2. Xác nhận phạm vi pairwise của bộ bốn ca.
3. Chỉ ra tổ hợp 20 triệu + DU + BAN_KHAC có được kiểm tra không.
4. Thêm ca để phát hiện lỗi bộ ba đã nêu.
5. Giải thích vì sao không được gọi bốn ca này là bao phủ đầy đủ bộ 42 ca.

### Bài 3. Tính kết quả tổ hợp

| Ca | Số tiền, đồng | Chứng từ | Phiên bản kết quả chứng từ |
|---|---:|---|---|
| T01 | 0 | DU | HIEN_TAI |
| T02 | 19.500.000,5 | THIEU | BAN_KHAC |
| T03 | 19.999.999 | DU | HIEN_TAI |
| T04 | 20.000.000 | DU | HIEN_TAI |
| T05 | 20.000.000 | THIEU | HIEN_TAI |
| T06 | 20.000.000 | DU | BAN_KHAC |
| T07 | 25.000.000 | CHUA_XAC_NHAN | HIEN_TAI |

Yêu cầu: nêu kết quả tiền, trạng thái sẵn sàng, có được chọn cấp không và việc tiếp theo. Không đánh giá chứng từ trước để bỏ qua lỗi tiền.

### Bài 4. Kiểm tra tác động đầu vào

Lấy T03 làm ca nền:

1. Chỉ đổi số tiền thành đúng 20 triệu.
2. Chỉ đổi chứng từ thành THIEU.
3. Chỉ đổi phiên bản thành BAN_KHAC.
4. Chỉ đổi mã phiếu.
5. Đổi đồng thời số tiền và phiên bản.

Nêu kết quả nào phải đổi, kết quả nào giữ nguyên về nghĩa và giới hạn của cách thay một yếu tố.

### Bài 5. Viết kịch bản gửi lại

Phiếu bản 1 có 19 triệu và đủ chứng từ; trước phân công có bản 2 đúng 20 triệu.

Yêu cầu:

1. Nêu các sự kiện và lần đánh giá cần giữ.
2. Xác định điều kiện để bản 2 được chọn giám đốc.
3. Nêu ca phát hiện dùng kết quả cũ.
4. Phân biệt kịch bản theo thời gian với hai ca tĩnh.
5. Ghi bằng chứng cần từ phần thực thi.

### Bài 6. Đọc chỉ số

Dùng M01–M06:

1. Tính tỷ lệ sai cấp và chờ trung bình.
2. Báo riêng M04–M06.
3. Nêu vì sao M05 vẫn thuộc mẫu số sai cấp.
4. Giải thích vì sao số ca thử không phải số phiếu vận hành.
5. Nêu dữ liệu để biết sai cấp do logic, đầu vào hay nơi phân công.

## 16. Tự đối chiếu

### Đối chiếu Bài 1

Có **7 × 3 × 2 = 42** tổ hợp dữ liệu rời rạc đã chọn. Chưa gồm kiểu string/null, tên thiếu, lịch sử nhiều lần gửi và bản logic khác.

Có thể dùng bảng vùng ở mục 6: tiền không hợp lệ dừng trước; tiền hợp lệ nhưng bằng chứng bản khác cần xác nhận lại; đúng bản THIEU bổ sung; chưa xác nhận làm rõ; đủ điều kiện mới theo ngưỡng.

Ca ngoài hợp đồng vẫn cần giữ nếu có thể đến từ nguồn, chẳng hạn chuỗi số hoặc null. Không gian yếu tố phải tránh những mô tả tự mâu thuẫn trong cùng một trường.

42 là số tổ hợp được thiết kế, chưa nói 42 ca đã chạy hoặc mọi dữ liệu thực tế đã được thử.

### Đối chiếu Bài 2

Trong P1–P4, từng cặp đều có đủ bốn tổ hợp nhị phân:

- A–D: dưới/thiếu, dưới/đủ, đúng/thiếu, đúng/đủ.
- A–V: dưới/hiện tại, dưới/bản khác, đúng/hiện tại, đúng/bản khác.
- D–V: thiếu/hiện tại, thiếu/bản khác, đủ/hiện tại, đủ/bản khác.

Bộ ba đúng 20 triệu + DU + BAN_KHAC chưa có. Thêm ca đó, kỳ vọng xác nhận lại và chưa có cấp.

Bốn ca chỉ bao phủ cặp cho ba yếu tố đã thu gọn. Không chứa trạng thái chưa xác nhận, số tiền không hợp lệ hoặc mọi giá trị biên của bộ lớn. Nó không bảo đảm mọi lỗi tương tác ba yếu tố.

### Đối chiếu Bài 3

| Ca | Kết quả |
|---|---|
| T01 | Số tiền 0 không hợp lệ; chưa dùng chứng từ để chọn cấp |
| T02 | Thập phân không hợp lệ; không làm tròn; chưa chọn cấp |
| T03 | Hợp lệ, chứng từ đủ đúng bản; trưởng bộ phận |
| T04 | Hợp lệ, chứng từ đủ đúng bản; giám đốc |
| T05 | Hợp lệ, chứng từ thiếu đúng bản; bổ sung trước, chưa có cấp |
| T06 | Tiền hợp lệ nhưng chưa có căn cứ chứng từ cho bản hiện tại; xác nhận lại, chưa cấp |
| T07 | Tiền hợp lệ, chứng từ chưa xác nhận; làm rõ, chưa cấp |

T02 có dữ liệu chứng từ bản khác nhưng lỗi tiền đã quyết định dừng đầu vào trước. Không làm như chứng từ đã được kiểm tra trước hoặc cấp đã được chọn.

### Đối chiếu Bài 4

Đổi số tiền T03 thành 20 triệu, giữ DU/HIEN_TAI, đổi cấp từ trưởng bộ phận sang giám đốc.

Đổi chứng từ thành THIEU thì chuyển bổ sung và chưa có cấp. Đổi phiên bản thành BAN_KHAC thì cần xác nhận lại theo hợp đồng thực hành.

Chỉ đổi mã phiếu không đổi vai trò nghiệp vụ, nhưng dấu vết phải gắn đúng mã mới. Đổi cả số tiền và phiên bản không cho phép chọn giám đốc vì điều kiện bằng chứng vẫn chưa đạt.

Thay từng yếu tố giúp hiểu tác động riêng, chưa thay kiểm tra các tổ hợp nhiều yếu tố cùng gây lỗi.

### Đối chiếu Bài 5

Giữ hai phiên bản, dữ liệu và kết quả kiểm tra tương ứng, mã lần đánh giá và việc sử dụng kết quả.

Bản 2 phải kiểm tra số tiền nguyên dương, xác nhận chứng từ có căn cứ cho bản 2 và chỉ sau đủ điều kiện mới chọn giám đốc.

Một ca phát hiện lỗi là kết quả của bản 1 đến muộn hoặc được lấy từ bộ nhớ cũ rồi dùng phân công bản 2. Hai ca tĩnh đúng không chứng minh cơ chế chọn phiên bản đúng theo thời gian.

Bằng chứng thực thi gồm đầu vào thật, phiên bản, các mốc xác nhận/chọn/phân công, kết quả con và lịch sử. Không tự tạo một dấu thời gian quá khứ bằng suy đoán.

### Đối chiếu Bài 6

M01–M05 đủ điều kiện đã phân công; M02 sai lần đầu:

```text
Tỷ lệ sai cấp = 1 / 5 × 100% = 20%
```

Chờ M01–M03 là 10, 20, 30 phút, trung bình **20 phút** trên ba phiếu có đủ mốc.

M04 đang chờ tuổi **40 phút**. M05 đã bắt đầu nhưng thiếu mốc, không coi như chưa bắt đầu hoặc gán 0. M06 thiếu chứng từ mà đã phân công là lỗi đầu vào riêng.

M05 có đủ dữ liệu điều kiện và cấp đầu cho chỉ số sai cấp; thiếu một trường thời gian không làm nó bị loại khỏi mọi chỉ số.

Ca thử là tình huống thiết kế; phiếu vận hành là đơn vị nghiệp vụ. Nhiều tổ hợp thử hoặc nhiều lần đánh giá không tự tạo thêm phiếu.

Cần dữ liệu/phiên bản, căn cứ, logic/phiên bản, kết quả con, rule/đầu ra và cấp đầu thực tế để phân loại nguyên nhân.

## 17. Hoàn thiện bộ kiểm thử có thể giải thích

Một bộ kiểm thử tổ hợp tốt cho biết các yếu tố và lớp giá trị được chọn, ràng buộc nào được áp dụng, tổ hợp nào đã có ca và đáp án dựa trên đâu. Nó cũng giữ ca biên, dữ liệu âm tính và các chuỗi thời gian cần thiết.

Không gọi pairwise là kiểm thử mọi tổ hợp. Không gọi bảng ca được viết ra là bằng chứng đã thực thi. Không dùng một đầu ra cuối đúng để bỏ dữ liệu mâu thuẫn ở giữa mạng.

Khi có kết quả thực thi, nối quan sát với môi trường, phiên bản và dữ liệu để người khác tái hiện. Cách làm đó giúp BA tìm đúng tác động của đầu vào, đánh giá giới hạn bao phủ và đề xuất sửa đúng lớp của quyết định.
