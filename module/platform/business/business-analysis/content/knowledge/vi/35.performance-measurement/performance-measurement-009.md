# Xử lý mùa vụ, thay đổi cơ cấu và các yếu tố gây nhiễu

Một chỉ số tốt lên sau thay đổi chưa tự chứng minh thay đổi tạo ra cải thiện. Kỳ sau có thể ít ngày cao điểm hơn, nhiều phiếu dễ hơn, được bổ sung nhân sự hoặc thiếu dữ liệu của các phiếu đang chờ lâu. Nếu không kiểm tra bối cảnh, BA có thể đề nghị mở rộng một giải pháp chưa hiệu quả hoặc đánh giá thấp một giải pháp đang giúp từng nhóm nhưng gặp tải khó hơn.

Bài học hướng dẫn cách làm cho phép so sánh có ý nghĩa: **giữ định nghĩa đo, nhìn chuỗi thời gian, phân tích cơ cấu, ghi các thay đổi đồng thời và chọn cách đánh giá phù hợp với câu hỏi**. Các phép phân tầng và chuẩn hóa giúp trả lời câu hỏi hẹp hơn; chúng không tự biến dữ liệu quan sát thành bằng chứng nhân quả.

Các mã, thời gian, chuỗi số liệu, nhóm và quan sát bổ sung dưới đây là **giả lập để học**. Tình huống chưa cung cấp dữ liệu thật, lịch mùa vụ, lịch chốt, SLA, mục tiêu, ngưỡng cảnh báo hoặc thẩm quyền quyết định của tổ chức. Không lấy số trong bài làm chính sách hay kết quả triển khai thực tế.

## 1. Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt mùa vụ, xu hướng, sự kiện một lần, thay đổi cơ cấu và lỗi đo.
- Giữ định nghĩa thời gian chờ, tỷ lệ sai cấp và mức bao phủ khi so trước/sau.
- Chọn kỳ so sánh phù hợp với nhịp nghiệp vụ và thời gian theo dõi.
- Tính trung bình có trọng số, phân tầng và chuẩn hóa trực tiếp theo một cơ cấu tham chiếu.
- Nhận diện trường hợp số chung tốt hơn dù các nhóm đều xấu đi.
- Lập danh mục yếu tố gây nhiễu tiềm năng và bằng chứng cần xác minh.
- Phân biệt yếu tố có trước thay đổi với yếu tố là hệ quả của thay đổi.
- Diễn giải so sánh có nhóm đối chiếu hoặc chuỗi thời gian cùng giả định và giới hạn.
- Viết kết luận mô tả, kết luận sau điều chỉnh và kiến nghị điều tra đúng phạm vi.

## 2. Bắt đầu từ câu hỏi cần trả lời

### 2.1. “Số thay đổi thế nào?” khác “vì sao thay đổi?”

Ba câu hỏi có mức yêu cầu khác nhau:

| Câu hỏi | Ví dụ | Căn cứ cần có |
|---|---|---|
| Mô tả vận hành | Kỳ B có chờ trung bình bao nhiêu? | Định nghĩa, nguồn, phạm vi và chất lượng dữ liệu |
| So sánh tương đương hơn | Nếu hai kỳ có cùng cơ cấu nhóm, số đo khác thế nào? | Phân nhóm phù hợp, trọng số tham chiếu và dữ liệu từng nhóm |
| Đánh giá tác động | Phần khác biệt nào do thay đổi đang xét tạo ra? | Thiết kế đánh giá, giả định và bằng chứng về các giải thích khác |

Một bảng trước/sau thường giúp trả lời câu hỏi đầu, có thể hỗ trợ câu hỏi thứ hai nếu có đủ dữ liệu. Nó chưa tự đáp ứng câu hỏi thứ ba.

Cần xác định mục tiêu trước khi chọn điều chỉnh. “Giải pháp có giúp toàn bộ vận hành không?” khác “giải pháp có giúp với cùng loại phiếu và cùng điều kiện tải không?”. Hai câu hỏi có thể cần cách đọc khác nhau.

### 2.2. Không giải thích bằng tên gọi

“Do mùa vụ”, “do cơ cấu” hoặc “do người dùng mới” đều là giả thuyết nếu chưa có dữ kiện phù hợp. Cần biết cơ chế, phạm vi, thời điểm và quan sát nào sẽ ủng hộ hoặc làm yếu giải thích đó.

Không dùng các nhãn này để bỏ qua hành vi sai rõ ràng. Phiếu đủ điều kiện đúng 20 triệu giao trưởng bộ phận vẫn trái quy tắc được cung cấp, dù xảy ra vào cao điểm.

### 2.3. Giữ riêng ba tầng kết luận

Có thể viết lần lượt:

1. **Quan sát:** số chung giảm từ A xuống B trong tập/kỳ đã xác định.
2. **Kiểm tra bối cảnh:** cơ cấu, lịch và mức bao phủ khác nhau như thế nào.
3. **Kết luận có giới hạn:** sau phân tầng/chuẩn hóa thấy gì; điều chưa đủ để quy nguyên nhân.

Trình bày cả số quan sát và số sau điều chỉnh nếu có. Không chỉ giữ một kết quả thuận lợi rồi giấu lựa chọn tham chiếu.

## 3. Nhận diện những nguồn làm phép so sánh lệch

### 3.1. Mùa vụ là mẫu lặp lại theo nhịp

Mùa vụ có thể gắn với ngày trong tuần, tháng, kỳ nghiệp vụ hoặc một nhịp đều khác. Để gọi là mẫu lặp, cần quan sát qua các chu kỳ và hiểu công việc có liên quan.

NIST mô tả mùa vụ là dao động có tính định kỳ và gợi ý bắt đầu bằng chuỗi theo thời gian, sau đó xem theo các nhóm mùa hoặc công cụ phù hợp. Bài dùng nguyên tắc này cho phân tích BA, chưa yêu cầu xây mô hình chuỗi thời gian chuyên sâu. [NIST — Seasonality](https://www.itl.nist.gov/div898/handbook/pmc/section4/pmc443.htm).

Không phải mọi mức tăng ở cuối tháng đều đã được chứng minh là mùa vụ. Có thể đó là một chiến dịch riêng, lỗi nguồn, thay đổi nhân sự hoặc một kỳ chưa đủ dữ liệu. Một năm có một điểm cao cũng chưa đủ để biết mẫu sẽ lặp ổn định.

### 3.2. Xu hướng, thay đổi bậc và sự kiện một lần

| Hiện tượng | Dấu hiệu cần xem | Ví dụ giả định cần xác minh |
|---|---|---|
| Xu hướng | Tăng/giảm dần qua nhiều mốc | Khối lượng giao dịch tăng lâu dài |
| Mùa vụ | Mẫu lặp theo nhịp có căn cứ | Một số ngày trong chu kỳ thường có nhiều việc hơn |
| Thay đổi bậc | Mức chuyển lên/xuống từ một mốc và còn duy trì | Thay nguồn, chính sách hoặc năng lực xử lý |
| Sự kiện một lần | Tác động gắn một sự kiện riêng | Gián đoạn hệ phụ thuộc hoặc nhập bù |
| Dao động ngẫu nhiên | Biến động chưa có mẫu ổn định/bằng chứng nguyên nhân | Chênh lệch nhỏ trong tập ít phiếu |

Các hiện tượng có thể cùng tồn tại. Một chuỗi vừa có xu hướng tăng vừa có nhịp tuần. Một thay đổi nguồn báo cáo có thể tạo bậc số liệu dù vận hành không đổi.

Không tự xóa điểm khác thường. Ghi nhận sự kiện, kiểm tra nguồn và nêu cách xử lý. Nếu phân tích cả có/không điểm đó, phải trình bày lý do và hai kết quả phù hợp.

### 3.3. Thay đổi cơ cấu là thay đổi tỷ trọng của các nhóm

Số chung có thể thay đổi vì tỷ trọng nhóm có mức khác nhau thay đổi, ngay cả khi kết quả mỗi nhóm không tốt lên.

Nhóm có thể là nhánh quy tắc, kênh, loại công việc, nhóm người dùng hoặc đặc điểm đầu vào có căn cứ. Cần định nghĩa nhóm nhất quán; không dùng kết quả đã xảy ra để tạo nhãn “dễ/khó” rồi coi đó là đặc điểm có trước.

Ví dụ phân loại “phiếu nhanh” bằng thời gian chờ sau khi xử lý sẽ tự gắn nhóm với kết quả. Nó không tương đương phân nhóm theo đặc điểm đầu vào được xác định trước.

### 3.4. Yếu tố gây nhiễu không phải mọi biến liên quan

Trong câu hỏi đánh giá tác động, một yếu tố gây nhiễu tiềm năng có thể liên quan cả việc nhóm nhận thay đổi và kết quả, tạo ra một giải thích khác cho chênh lệch quan sát.

Ví dụ giả lập: nhóm có nhiều người thành thạo hơn được chọn thí điểm trước, và năng lực đó cũng có thể làm chờ thấp hơn. So thí điểm với nhóm khác có thể trộn tác động của năng lực sẵn có với tác động của giải pháp.

Trong so trước/sau, các biến động đồng thời như bổ sung nhân sự hoặc đổi quy tắc tiếp nhận cũng cần được kiểm tra như giải thích thay thế. Không tự gọi chúng là nguyên nhân đã xác minh.

### 3.5. Lỗi đo và thiếu dữ liệu là một lớp khác

| Vấn đề đo | Cách có thể làm số đẹp giả |
|---|---|
| Chỉ lấy phiếu đã bắt đầu | Bỏ phiếu đang chờ lâu |
| Thiếu mốc bị gán 0 | Kéo trung bình xuống |
| Dùng cấp hiện tại thay cấp đầu | Che sai đã chuyển đúng |
| Bản sao/lần truyền bị đếm mới | Đổi mẫu số |
| Quy tắc chọn kỳ thay đổi | So hai tập không tương đương |
| Dữ liệu kỳ sau chưa tới đủ | Bỏ phần chưa quan sát |
| Nguồn giờ thay từ nghiệp vụ sang nạp | Tạo thay đổi mốc không phải thay đổi vận hành |

Trước điều chỉnh mùa vụ hoặc mô hình gây nhiễu, cần biết có đang đo cùng một khái niệm không. Một mô hình phức tạp không sửa được ý nghĩa dữ kiện bị thay đổi mà không được nhận diện.

## 4. Giữ hợp đồng đo trước khi so sánh

### 4.1. Căn cứ phê duyệt phải giữ nguyên nghĩa

Dữ kiện của tình huống:

1. **Trước tiên kiểm tra tiền là số nguyên dương.**
2. Tiền hợp lệ nhưng thiếu chứng từ: **trả lại bổ sung trước chọn cấp**.
3. Tiền hợp lệ và đủ chứng từ:
   - Dưới **20.000.000 VND**: trưởng bộ phận.
   - Từ **20.000.000 VND**, gồm bằng ngưỡng: giám đốc.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Không có danh mục chứng từ, SLA, thẩm quyền đổi quy tắc hoặc quy tắc lịch sử khác trong đầu vào. Không bịa giai đoạn cũ cho phép trưởng bộ phận duyệt đúng 20 triệu để giải thích số liệu sai.

### 4.2. Tỷ lệ sai cấp lần đầu trong bài

- Mẫu số: phiếu tiền nguyên dương, đã xác nhận đủ chứng từ và có cấp giao đầu thực tế đã xác minh.
- Tử số: phiếu trong mẫu số có cấp giao đầu khác cấp đúng theo quy tắc.
- Giữ sai cấp đầu dù sau đó giao lại đúng.
- Phiếu tiền không hợp lệ hoặc thiếu chứng từ nhưng vẫn định tuyến báo riêng.
- Mẫu số 0 không phải tỷ lệ sai 0%.
- Báo số phiếu đủ điều kiện nghiệp vụ nhưng chưa biết cấp đầu, không tự coi đúng.

Kỳ vọng phải gắn với đầu vào có căn cứ ở lúc giao đầu. Không dùng tiền/chứng từ đã sửa sau để đánh giá hành động trước.

### 4.3. Thời gian chờ trong bài

```text
Chờ hoàn tất = Người nhận đầu bắt đầu xử lý − Phân công lần đầu
```

Phạm vi minh họa là phiếu đã xác nhận tiền nguyên dương và đủ chứng từ. Chỉ tính khoảng hoàn tất khi có hai mốc phù hợp:

- Xác nhận chưa bắt đầu tại mốc chốt: tuổi chờ mở báo riêng.
- Chưa biết đã bắt đầu hay chưa: chưa xác định.
- Thiếu mốc giao: chưa đủ dữ kiện.
- Không dùng giờ sao chép thay mốc nghiệp vụ.
- Không trộn mốc đúng cấp bắt đầu sau chuyển lại với mốc người nhận đầu bắt đầu.

“Chờ hoàn tất” nói khoảng chờ đã có mốc kết thúc, không có nghĩa phiếu đã duyệt xong.

### 4.4. Ví dụ giới hạn quan sát

**Giả lập, cùng ngày/cùng quy ước, mốc chốt 10:00.** Các cấp đầu có ghi đã xác minh là hành vi thật trong ví dụ.

| Phiếu | Tiền VND | Chứng từ | Cấp giao đầu | Giao đầu | Người nhận đầu bắt đầu |
|---|---:|---|---|---|---|
| V01 | 19.999.999 | Đủ | Trưởng bộ phận, đã xác minh | 09:00 | 09:06 |
| V02 | 20.000.000 | Đủ | Trưởng bộ phận, đã xác minh | 09:10 | 09:14 |
| V03 | 30.000.000 | Đủ | Giám đốc, đã xác minh | 09:20 | Xác nhận chưa bắt đầu tại 10:00 |
| V04 | 5.000.000 | Đủ | Trưởng bộ phận, đã xác minh | 09:30 | Chưa xác minh |
| V05 | 25.000.000 | Thiếu | Giám đốc, đã xác minh | 09:15 | 09:18 |
| V06 | 0 | Đủ | Trưởng bộ phận, đã xác minh | 09:05 | 09:09 |
| V07 | 18.000.000 | Đủ | Chưa xác minh | Chưa xác minh | Chưa xác minh |

Kết quả:

- Đủ điều kiện nghiệp vụ: V01–V04/V07, tổng **5**.
- Đủ bằng chứng sai cấp: V01–V04, tổng **4**; V02 sai → **1/4 = 25%**.
- Cấp đầu xác minh trong nhóm đủ điều kiện: **4/5**; V07 chưa biết.
- Chờ hoàn tất: V01 6 phút, V02 4 phút → trung bình **5 phút trên 2 phiếu**.
- V03 đang mở **40 phút**; V04/V07 chưa đủ dữ kiện chờ.
- V05 vi phạm chứng từ, V06 vi phạm tiền, báo riêng.

Nếu kỳ trước đủ mốc hơn kỳ sau, chênh lệch trung bình hoàn tất có thể chịu sai lệch chọn phần quan sát. Không đưa phần chưa biết thành 0 để tạo một phép so “đầy đủ”.

## 5. Xử lý mùa vụ bằng so sánh lịch có căn cứ

### 5.1. Nhìn nhiều mốc trước khi kết luận

Một bảng hai ô trước/sau khó cho biết đã có nhịp lặp hoặc xu hướng từ trước hay chưa. Có thể chuẩn bị chuỗi theo một đơn vị thời gian phù hợp, giữ:

- Giá trị chỉ số và số quan sát.
- Phần đang mở/chưa xác minh.
- Đặc điểm cơ cấu quan trọng.
- Khối lượng và nguồn lực có dữ kiện.
- Các mốc thay đổi, sự kiện hoặc gián đoạn đã xác minh.

Đơn vị thời gian cần đủ phù hợp công việc. Gộp quá rộng có thể che nhịp; chia quá nhỏ làm mỗi ô ít phiếu và biến động mạnh. Không tự đặt số tuần/tháng tối thiểu chung cho mọi quy trình; cần đủ chu kỳ và dữ liệu cho câu hỏi đang xét.

### 5.2. Ví dụ nhịp ngày trong tuần

**Số giả lập độc lập để luyện so sánh lịch**, không phải dữ liệu V01–V07. Giả sử các khoảng trong bảng đã hoàn tất, có cùng định nghĩa và mức xác minh; mỗi ô có **10 phiếu**. Tên ngày là nhãn lịch trong ví dụ, không khẳng định đơn vị nào làm việc vào lịch cụ thể.

| Ngày | Kỳ A: chờ trung bình | Kỳ B: chờ trung bình |
|---|---:|---:|
| Thứ Hai | 40 phút | 30 phút |
| Thứ Ba | 20 phút | 15 phút |
| Thứ Tư | 20 phút | 15 phút |
| Thứ Năm | 20 phút | 15 phút |
| Thứ Sáu | 20 phút | 15 phút |

Nếu chỉ lấy thứ Hai A so với thứ Sáu B:

```text
40 xuống 15 phút: giảm 25 phút, tương đương 62,5% của mức 40
```

So cùng loại ngày và cả tuần trong ví dụ:

- Thứ Hai: 40 xuống 30, giảm **25%**.
- Các ngày còn lại: 20 xuống 15, giảm **25%**.
- Trung bình A: **(40 + 20 + 20 + 20 + 20)/5 = 24 phút**.
- Trung bình B: **(30 + 15 + 15 + 15 + 15)/5 = 18 phút**.
- Trung bình tuần giảm **6 phút**, tương đương **25%**.

Vì mỗi ô có 10 phiếu, trọng số ngày bằng nhau đúng trong ví dụ. Nếu số phiếu khác nhau, phải dùng trọng số phù hợp hoặc nêu rõ câu hỏi đang đo trung bình theo ngày thay vì theo phiếu.

Bảng cho thấy rủi ro chọn ngày không tương đương. Chỉ hai kỳ này chưa đủ để chứng minh một mùa vụ ổn định hoặc tác động của giải pháp. Cần thêm chu kỳ và thông tin các thay đổi khác.

### 5.3. So cùng kỳ không loại hết khác biệt

So thứ Hai với thứ Hai hoặc tháng này với cùng tháng trước đó có thể giúp kiểm soát một phần lịch. Vẫn phải xem:

- Số ngày hoạt động và ngày nghỉ có giống không.
- Một sự kiện theo lịch có dịch chuyển giữa các kỳ không.
- Khối lượng, cơ cấu và nguồn lực có đổi không.
- Định nghĩa đo và dữ liệu có tương đương không.
- Có xu hướng dài hạn hoặc thay đổi hệ phụ thuộc không.

Không gọi chênh lệch cùng kỳ là “đã loại hết mùa vụ”. Một kỳ trước đó có sự cố riêng cũng có thể làm đường cơ sở không đại diện.

### 5.4. Đọc theo thời gian và theo pha của chu kỳ

Có thể trình bày hai góc:

1. Chuỗi thời gian gốc để thấy trình tự và các mốc sự kiện.
2. Bảng/biểu đồ nhóm theo pha có căn cứ, chẳng hạn cùng ngày trong chu kỳ.

Nếu nghi có nhịp chốt nghiệp vụ, cần người hiểu quy trình xác nhận mốc đó. Không áp lịch giả định chỉ vì tên chương nói mùa vụ.

Với chuỗi dài và cần tách xu hướng/mùa vụ để ước lượng, có thể cần chuyên môn chuỗi thời gian. Phải mô tả dữ liệu, phương pháp, giả định và độ bất định. Không lấy trung bình một vài ngày rồi tự gọi là dữ liệu đã điều chỉnh mùa vụ.

### 5.5. Làm trơn không đồng nghĩa điều chỉnh mùa vụ

Trung bình trượt có thể giúp nhìn xu hướng nhưng cũng có thể:

- Làm phản ứng sau thay đổi trông chậm.
- Trộn dữ liệu trước/sau trong cùng điểm.
- Che điểm bất thường hoặc nhóm ít quan sát.
- Tạo các điểm liên quan với nhau do cửa sổ chồng lấn.

Nếu dùng, ghi rõ cửa sổ, trọng số và dữ liệu nằm trong mỗi điểm; giữ chuỗi gốc. Không suy số ngày độc lập bằng số điểm của một chuỗi đã làm trơn.

Không lấy sự “mượt” của đường làm bằng chứng chất lượng hoặc hiệu quả.

## 6. Xử lý thay đổi cơ cấu bằng phân tầng và chuẩn hóa

### 6.1. Trung bình chung là trung bình có trọng số

Với các nhóm không chồng lấn bao phủ phạm vi:

```text
Trung bình chung = Tổng(nhóm: số phiếu × trung bình nhóm)
                   / Tổng số phiếu
```

Nếu số phiếu mỗi nhóm thay đổi, số chung có thể đổi ngay cả khi trung bình nhóm không cải thiện.

Đối với tỷ lệ:

```text
Tỷ lệ chung = Tổng tử số / Tổng mẫu số
```

Không lấy trung bình đơn giản các phần trăm khi mẫu số khác nhau, trừ khi câu hỏi chủ đích dùng trọng số nhóm bằng nhau và đã nêu rõ. Tỷ trọng cho tỷ lệ phải dựa trên mẫu số của tỷ lệ, không tự lấy số phiếu thô ngoài điều kiện tham gia.

### 6.2. Ví dụ đảo chiều giữa số chung và từng nhóm

**Tập số giả lập độc lập**, mọi phiếu trong bảng đều có tiền nguyên dương, chứng từ đầy đủ, có khoảng chờ hoàn tất phù hợp. Hai nhóm theo **tiền tại đầu vào**:

- Nhóm D: dưới 20.000.000 VND.
- Nhóm T: từ 20.000.000 VND, gồm đúng ngưỡng.

Đây là nhánh quy tắc được cung cấp. Việc thời gian hai nhóm khác nhau trong bảng chỉ là dữ liệu mẫu; không thêm quy tắc nhóm T phải chờ lâu hơn.

| Nhóm đầu vào | Kỳ A: số phiếu | Kỳ A: chờ trung bình | Kỳ B: số phiếu | Kỳ B: chờ trung bình |
|---|---:|---:|---:|---:|
| D — dưới 20 triệu | 10 | 2 phút | 90 | 3 phút |
| T — từ 20 triệu | 90 | 20 phút | 10 | 25 phút |
| Tổng | 100 | Cần tính | 100 | Cần tính |

Tính số chung:

```text
A = (10 × 2 + 90 × 20)/100 = 18,2 phút
B = (90 × 3 + 10 × 25)/100 = 5,2 phút
```

Số chung giảm **13 phút**, trong khi:

- Nhóm D tăng **1 phút**.
- Nhóm T tăng **5 phút**.
- Cơ cấu nhóm D tăng từ **10% lên 90%**.

Không viết “mọi nhánh đều nhanh hơn”. Hiện tượng tổng hợp và phân nhóm có thể cho hướng trái ngược thường được gọi là nghịch lý Simpson; điều cần làm là hiểu dữ liệu và câu hỏi, không chỉ đặt tên hiện tượng.

### 6.3. Chuẩn hóa trực tiếp: giữ cùng cơ cấu tham chiếu

Chọn một cơ cấu tham chiếu có lý do trước khi kết luận. Ví dụ dùng cơ cấu kỳ A làm tham chiếu cho bài tập:

- D: **10%**.
- T: **90%**.

Tính mỗi kỳ với cùng trọng số:

```text
A chuẩn hóa = 0,10 × 2 + 0,90 × 20 = 18,2 phút
B chuẩn hóa = 0,10 × 3 + 0,90 × 25 = 22,8 phút
Chênh lệch B − A = +4,6 phút
```

Kết quả này trả lời: **nếu dùng cùng tỷ trọng D/T như kỳ A, trung bình từ các mức nhóm quan sát sẽ khác thế nào?**

Nó là số tổng hợp phục vụ so sánh theo cơ cấu cố định, không phải thời gian thật mà 100 phiếu B đã trải qua. Số vận hành quan sát của B vẫn là 5,2 phút.

Chưa được viết “giải pháp làm chậm 4,6 phút” vì chuẩn hóa hai nhóm này chưa kiểm soát mọi yếu tố và chưa xác lập tác động nhân quả.

### 6.4. Lựa chọn trọng số có thể đổi câu hỏi

Nếu chọn tham chiếu D/T bằng nhau **50%/50%**:

```text
A = 0,5 × 2 + 0,5 × 20 = 11 phút
B = 0,5 × 3 + 0,5 × 25 = 14 phút
Chênh lệch = +3 phút
```

Hướng vẫn xấu hơn trong cả hai lựa chọn vì mọi nhóm đều tăng, nhưng độ lớn khác. Cơ cấu 50/50 không có nghĩa vận hành thực tế có số phiếu hai nhóm bằng nhau.

Có thể dùng cơ cấu đường cơ sở, cơ cấu chung hoặc một quần thể đích đã xác nhận, tùy mục đích. Cần ghi lý do, giữ cùng trọng số giữa kỳ và không chọn trọng số sau khi xem kết quả chỉ để có số thuận lợi.

Nếu một nhóm không có dữ liệu ở một kỳ, chưa có trung bình/tỷ lệ nhóm để tự điền 0. Có thể cần giới hạn phần so sánh chung, thu thêm dữ liệu hoặc thiết kế khác. Phải giữ câu hỏi và giới hạn khi loại nhóm khỏi so sánh.

### 6.5. Phân tầng theo đầu vào, không chỉ cấp thực tế

Trong bài đo sai cấp, nếu phân nhóm theo **cấp đã giao**, chính hành vi sai có thể đưa phiếu sang nhóm khác. Ví dụ đúng 20 triệu giao trưởng bộ phận có thể bị nằm vào “nhóm trưởng bộ phận” và làm so sánh méo.

Để xem nhánh quy tắc, dùng nhóm tiền đầu vào có căn cứ, cùng trạng thái chứng từ theo định nghĩa. Cấp giao đầu vẫn là kết quả để đối chiếu.

Cần giữ:
- Đúng 20 triệu thuộc nhóm **từ 20 triệu**.
- Tiền không hợp lệ và thiếu chứng từ không được ép vào hai nhánh đủ điều kiện.
- Dữ kiện đầu vào chưa xác minh báo riêng.
- Không thay nhóm của phiếu bằng tiền được sửa sau khi đã giao nếu đang đo hành động đầu.

### 6.6. Ví dụ tỷ lệ: báo số sai, mẫu số và tỷ lệ

**Tập tỷ lệ giả lập độc lập với bảng thời gian**, tất cả phiếu đủ điều kiện và cấp giao đầu đã xác minh:

| Nhánh đầu vào | A: số sai / mẫu số | A: tỷ lệ | B: số sai / mẫu số | B: tỷ lệ |
|---|---:|---:|---:|---:|
| D — dưới 20 triệu | 2/100 | 2% | 27/900 | 3% |
| T — từ 20 triệu | 90/900 | 10% | 15/100 | 15% |
| Chung | 92/1.000 | 9,2% | 42/1.000 | 4,2% |

Số chung giảm **5 điểm phần trăm**, nhưng từng nhánh đều có tỷ lệ sai cao hơn.

Chuẩn hóa theo cơ cấu A, D/T = 10%/90%:

```text
A = 0,10 × 2% + 0,90 × 10% = 9,2%
B = 0,10 × 3% + 0,90 × 15% = 13,8%
Chênh lệch chuẩn hóa = +4,6 điểm phần trăm
```

Không gọi số quan sát 4,2% là sai công thức; nó đúng cho cơ cấu B trong tập. Vấn đề là suy từ nó rằng từng nhánh hoặc tác động riêng của thay đổi đã tốt hơn.

Không trộn tập tỷ lệ này với bảng thời gian để tính một KPI chung; chúng là các bộ số độc lập.

### 6.7. Phân tầng không có nghĩa chia vô hạn

Chia quá nhiều lớp có thể tạo ô rất ít phiếu, nhóm không còn đủ dữ liệu so sánh và rủi ro chọn kết quả ngẫu nhiên thuận lợi. Cần chọn nhóm từ hiểu biết quy trình, giả thuyết và mục tiêu, nêu số quan sát.

Không gộp nhóm có ý nghĩa khác nhau chỉ để đủ mẫu nếu việc gộp làm mất câu hỏi. Khi dữ liệu ít, nói chưa đủ, thu thêm hoặc hạn chế kết luận. Một tỷ lệ 0/1 không mang cùng độ chắc chắn với 0 trên một tập lớn.

Nếu cần suy rộng, ước lượng độ bất định phải phù hợp thiết kế, sự phụ thuộc và đơn vị dữ liệu. Bài không tính kiểm định hoặc khoảng tin cậy từ những bảng số học minh họa này.

## 7. Lập danh mục yếu tố gây nhiễu và thay đổi đồng thời

### 7.1. Dùng hiểu biết quy trình để tìm giải thích khác

Trước khi quy kết kết quả cho hệ mới hoặc quy trình To-Be, ghi lại những gì có thể cùng thay đổi:

| Yếu tố cần xem xét | Dữ kiện nên tìm | Vai trò cần làm rõ |
|---|---|---|
| Khối lượng tiếp nhận | Số đối tượng, nhịp đến và phạm vi kỳ | Có trước hay là hệ quả thay đổi? |
| Cơ cấu đầu vào | Nhánh tiền, loại/kênh công việc có căn cứ | Thay tỷ trọng có giải thích số chung? |
| Nguồn lực | Khả năng tiếp nhận, kinh nghiệm, lịch phân công đã xác nhận | Nhóm thí điểm có khác từ trước? |
| Quy tắc/phạm vi | Phiên bản quy tắc, điều kiện và nhóm được xử lý | Đang so cùng công việc không? |
| Hệ phụ thuộc | Gián đoạn, thay endpoint, khả năng tiếp nhận | Có tác động riêng cùng lúc? |
| Hướng dẫn/thực hành | Đào tạo hoặc cách thao tác mới được ghi nhận | Là thành phần của thay đổi hay việc khác? |
| Ghi nhận dữ liệu | Trường mới, mốc mới, độ trễ, mức xác minh | Hành vi đổi hay cách đo đổi? |
| Lựa chọn triển khai | Ai được chọn trước và vì sao | Có ưu tiên nhóm vốn thuận lợi? |

Bảng là danh mục câu hỏi, chưa khẳng định mọi yếu tố có mặt. Không tự bịa lịch nhân sự hoặc tải để giải thích kết quả.

### 7.2. Ghi một nhật ký bối cảnh có phiên bản

Mẫu:

```text
Mốc và phạm vi:
Thay đổi/sự kiện:
Nguồn xác nhận:
Nhóm đối tượng chịu ảnh hưởng:
Kết quả có thể bị tác động và cơ chế dự kiến:
Có trước thay đổi, đồng thời hay là hệ quả:
Bằng chứng đã có / phần chưa biết:
Cách đưa vào phân tích:
Người tiếp nhận làm rõ:
```

Nhật ký giúp kiểm tra các mốc trên chuỗi dữ liệu. Không dùng một câu chuyện nhớ lại sau khi thấy số để tự gọi là bằng chứng đầy đủ.

Nếu nhiều thành phần được thay cùng nhau, cần nêu đang đánh giá **gói thay đổi** hay một thành phần riêng. Không gán toàn bộ chênh lệch cho bảng DMN nếu đồng thời có tăng hỗ trợ, đổi hàng đợi và thay nguồn báo cáo.

### 7.3. Phân biệt yếu tố có trước với biến trung gian

Hai sơ đồ giả lập khác nhau:

```text
Trường hợp A — năng lực sẵn có ảnh hưởng lựa chọn và kết quả

Năng lực sẵn có ──> được chọn thí điểm
       |
       v
Thời gian chờ
```

Đây là yếu tố gây nhiễu tiềm năng: nhóm thí điểm vốn có lợi thế. Cần xem dữ liệu trước, cách chọn và khả năng so sánh.

```text
Trường hợp B — cơ chế dự kiến của giải pháp

Giải pháp ──> hiển thị công việc rõ hơn ──> bắt đầu sớm hơn
```

“Hiển thị công việc rõ hơn” ở đây là **biến trung gian** trong giả thuyết. Nếu muốn đánh giá tác động tổng của giải pháp, giữ cố định biến trung gian có thể loại bỏ chính phần tác động cần đo.

Không đưa mọi trường vào một mô hình rồi gọi là “đã kiểm soát hết”. Cần biết quan hệ và câu hỏi muốn ước lượng. Sơ đồ là giả thuyết cần kiểm chứng, không tự là kết luận kiến trúc hoặc quan hệ nhân quả thật.

### 7.4. Một biến có thể có vai trò khác theo thời điểm

Tải tiếp nhận có thể là yếu tố bên ngoài đã tăng trước triển khai. Nó cũng có thể tăng sau giải pháp vì người dùng tiếp cận dễ hơn. Điều chỉnh tải trong hai trường hợp có thể trả lời câu hỏi khác nhau.

Tương tự, cơ cấu có thể đổi vì mùa vụ, vì tiêu chí chọn thí điểm, hoặc vì giải pháp thật sự giúp tiếp nhận một nhóm mới. Nếu loại bỏ tác động cơ cấu mà không nêu câu hỏi, có thể bỏ đi một lợi ích hoặc tác dụng phụ thực tế.

Cần tách:

- Số vận hành thực tế với cơ cấu đang xảy ra.
- So sánh trong cơ cấu cố định để hiểu mức từng nhóm.
- Đánh giá tác động tổng hay tác động có điều kiện.

Không chọn một trong ba rồi gọi đó là câu trả lời duy nhất.

### 7.5. Tránh chọn mẫu theo kết quả sau thay đổi

Ví dụ chỉ phân tích phiếu đã hoàn tất có thể ưu tiên phiếu dễ và nhanh. Nếu giải pháp làm thêm nhiều phiếu khó được xử lý, cơ cấu phần hoàn tất cũng đổi. So mỗi trung bình phần hoàn tất có thể đánh giá sai.

Cần định nghĩa nhóm từ mốc/đặc điểm trước kết quả khi phù hợp, theo dõi trạng thái tại chốt và mức bao phủ. Nếu phân tích toàn bộ thời gian tới sự kiện với trường hợp còn mở, có thể cần phương pháp chuyên môn phù hợp; không tự trộn tuổi đang mở như thời gian hoàn tất.

Không loại phiếu có sự cố sau thay đổi chỉ vì “không đại diện vận hành bình thường” nếu mục tiêu là đánh giá trải nghiệm thật của toàn phạm vi. Có thể phân tích riêng và công khai cách tính tổng.

## 8. Chọn thiết kế so sánh phù hợp

### 8.1. Thang lựa chọn theo câu hỏi và dữ liệu

| Cách làm | Giúp gì? | Giới hạn chính |
|---|---|---|
| Trước/sau cùng định nghĩa | Mô tả diễn biến | Có thể trộn mùa vụ, xu hướng và thay đổi đồng thời |
| So cùng pha lịch | Giảm một phần khác biệt theo nhịp | Không tự giữ cơ cấu/nguồn lực tương đương |
| Phân tầng/chuẩn hóa | So trong nhóm hoặc cùng tỷ trọng | Chỉ xử lý các nhóm đã chọn, chưa chứng minh nhân quả |
| Chuỗi thời gian nhiều mốc | Thấy xu hướng, nhịp, thay đổi mức/độ dốc | Cần dữ liệu và giả định; mốc trùng sự kiện khác gây khó |
| Nhóm đối chiếu phù hợp | Có thêm căn cứ về diễn biến nếu không nhận thay đổi | Lựa chọn nhóm và khác biệt không quan sát còn quan trọng |
| Thử nghiệm phân bổ phù hợp | Tạo cơ sở mạnh hơn cho đánh giá tác động trong thiết kế | Phải khả thi, đúng đơn vị, theo dõi tác dụng phụ và chất lượng thực hiện |

Không có một phương pháp thắng trong mọi hoàn cảnh. Cần thiết kế trước khi thu/phát hành kết luận nếu quyết định đòi hỏi đánh giá tác động. Nếu chỉ có dữ liệu quan sát hạn chế, báo đúng mức kết luận thay vì dùng thuật ngữ thống kê để làm số có vẻ chắc hơn.

### 8.2. Ví dụ so chênh lệch giữa hai nhóm

**Bảng giả lập độc lập**, giả sử cùng định nghĩa chờ và số liệu trong bảng đã được tính đúng:

| Nhóm | Trước | Sau | Chênh lệch sau − trước |
|---|---:|---:|---:|
| Nhóm nhận thay đổi | 20 phút | 12 phút | −8 phút |
| Nhóm đối chiếu không nhận thay đổi | 15 phút | 11 phút | −4 phút |

Phép chênh lệch của chênh lệch:

```text
(12 − 20) − (11 − 15) = −8 − (−4) = −4 phút
```

Số −4 phút cho thấy mức giảm của nhóm nhận thay đổi lớn hơn mức giảm của nhóm đối chiếu 4 phút trong bảng. Nếu chỉ nhìn trước/sau nhóm nhận thay đổi thì thấy −8 phút, có thể bỏ qua phần diễn biến chung.

Để diễn giải −4 là tác động còn cần thiết kế và giả định phù hợp. Magenta Book mô tả phương pháp difference-in-differences dựa trên việc so trước/sau ở nhóm nhận và nhóm không nhận, với giả định xu hướng phản thực tế của hai nhóm sẽ tiếp tục song song nếu không có can thiệp. [GOV.UK — Magenta Book Annex A, mục A2.7](https://www.gov.uk/government/publications/the-magenta-book/magenta-book-annex-a-analytical-methods-for-use-within-an-evaluation-html).

**Bảng hai mốc này chưa đủ kiểm tra giả định đó.** Cần xem thêm diễn biến trước, cơ cấu, nguồn, mức quan sát, việc nhóm đối chiếu có chịu ảnh hưởng lan truyền hay thay đổi riêng không. Hai nhóm không cần cùng mức ban đầu để công thức có nghĩa; nhưng khác mức cũng không bảo đảm xu hướng phù hợp.

Không viết “đã loại hết yếu tố gây nhiễu nhờ trừ hai lần”. Một thay đổi chỉ ảnh hưởng nhóm nhận cùng lúc vẫn có thể tạo giải thích khác.

### 8.3. Chuỗi thời gian bị gián đoạn cần nhiều hơn một đường kẻ

Khi có nhiều mốc trước/sau, có thể xem mức và xu hướng thay đổi quanh thời điểm can thiệp, đồng thời xét lịch/nhịp và các mốc khác. Để ước lượng đáng tin cần chuyên môn phù hợp về phụ thuộc theo thời gian, đặc tả và độ bất định.

Chỉ vẽ đường dọc tại ngày triển khai không chứng minh phần sau khác vì triển khai. Nếu cùng ngày nguồn ghi nhận được đổi, mức nhảy có thể là thay đổi đo. Nếu từ trước đã giảm, một kết quả thấp hơn sau chưa chắc vượt xu hướng cũ.

Nếu cần mô hình, lưu dữ liệu gốc, quyết định lựa chọn và kiểm tra độ nhạy. Không xây nhiều mô hình rồi chỉ giữ mô hình cho tác động mong muốn.

### 8.4. Khi thử nghiệm khả thi

Thử nghiệm phân bổ có thể giúp giảm khác biệt ban đầu nếu thực hiện đúng. Cần xác định đơn vị phân bổ, đơn vị đo, nguy cơ lan truyền giữa nhóm, dữ liệu và cách quyết định trước khi xem kết quả.

Trong luồng phê duyệt, không thử nghiệm bằng cách cho một nhóm vi phạm quy tắc tiền/chứng từ hoặc ngưỡng đã được cung cấp. Có thể nghiên cứu những cách thực hiện hợp lệ nếu có quyền và thiết kế phù hợp. Bài không cho phép tổ chức thử nghiệm thật hoặc chọn cỡ mẫu/kiểm định cụ thể.

Nếu nhiều phiếu cùng người nhận hoặc cùng đội, các quan sát có thể phụ thuộc. Không coi mọi dòng phiếu là đơn vị hoàn toàn độc lập để suy độ chắc chắn mà chưa kiểm tra thiết kế.

### 8.5. Khi không có nhóm đối chiếu

Vẫn có thể tạo hồ sơ tốt hơn bằng cách:

- Giữ chuỗi nhiều mốc và cùng định nghĩa.
- So pha lịch có căn cứ.
- Phân tầng/chuẩn hóa cơ cấu.
- Ghi sự kiện đồng thời và chất lượng nguồn.
- Thu bằng chứng quy trình về cơ chế dự kiến.
- Phân tích các lựa chọn giả định và phần không biết.

Kết quả có thể hỗ trợ học tập và quyết định tiếp tục điều tra, nhưng phải nêu giới hạn quy nguyên nhân. Không đặt một nhóm không tương đương vào bảng chỉ để có cột “đối chứng”.

## 9. Kiểm tra độ nhạy và diễn đạt kết luận

### 9.1. Độ nhạy không phải tìm cách làm số thuận lợi

Có thể hỏi:

| Lựa chọn phân tích | Điều cần so |
|---|---|
| Cửa sổ trước/sau hợp lý khác nhau | Hướng/độ lớn có phụ thuộc một kỳ đặc biệt? |
| Cùng pha lịch so với số thô | Có khác biệt do lịch? |
| Trọng số tham chiếu có lý do | Kết luận cơ cấu có ổn định không? |
| Các nhóm đủ quan sát | Số chung có che một nhóm xấu đi? |
| Có/không sự kiện đặc biệt đã xác minh | Tác động có bị chi phối bởi sự kiện đó? |
| Các mức dữ liệu đã xác minh | Mất dữ kiện có thể đổi kết luận thế nào? |

Chọn các kiểm tra từ câu hỏi và rủi ro, công khai lý do. Không thay điểm bắt đầu, bỏ ngoại lệ hoặc gộp nhóm sau khi xem số mà không giữ dấu vết.

Nếu kết luận đổi hướng giữa các lựa chọn đều có lý do, báo kết quả nhạy và cần dữ liệu/thiết kế tốt hơn. Không chỉ đưa phiên bản mong muốn.

### 9.2. Các phát biểu có mức chắc chắn khác nhau

- **Mô tả:** “Trong tập quan sát, trung bình kỳ B là 5,2 phút so với 18,2 ở A.”
- **Theo nhóm:** “Cả hai nhóm đầu vào đều có trung bình cao hơn.”
- **Chuẩn hóa:** “Với trọng số 10%/90% của A, số tổng hợp B là 22,8 phút.”
- **Giới hạn:** “Điều chỉnh hai nhóm chưa tách được mùa vụ, nguồn lực và các thay đổi đồng thời.”
- **Kiến nghị:** “Cần kiểm tra chuỗi theo lịch, mức bao phủ và bối cảnh trước khi quy kết cho giải pháp.”

Không rút gọn thành “giải pháp giảm chờ 71,4%” chỉ vì số chung 18,2 xuống 5,2. Phép giảm tương đối của số quan sát có thể tính được, nhưng gán “giải pháp” là một khẳng định nguyên nhân khác.

### 9.3. Đừng để điều chỉnh che vấn đề cần hành động

Nếu phát hiện sai cấp hoặc vi phạm điều kiện tiền/chứng từ, vẫn ghi nhận và chuyển xử lý theo trách nhiệm thực tế. Chưa biết phần lỗi do triển khai không có nghĩa được bỏ qua lỗi hiện tại.

Tương tự, không “điều chỉnh mùa vụ” để xóa các khoảng chờ cao khỏi báo cáo trải nghiệm thật. Số thô mô tả việc đã xảy ra; số điều chỉnh giúp câu hỏi so sánh. Cần giữ cả hai khi có ích, cùng giới hạn.

## 10. Quy trình thực hành cho BA

### 10.1. Từ báo cáo trước/sau tới hồ sơ có thể xem xét

Có thể đi theo các bước:

1. **Chốt câu hỏi.** Đang mô tả vận hành, so trong cùng cơ cấu hay đánh giá tác động tổng của thay đổi?
2. **Giữ hợp đồng đo.** Phạm vi, đơn vị đếm, mốc, nguồn, quy tắc và phần chưa biết phải rõ.
3. **Kiểm tra mức quan sát.** Kỳ sau có đủ thời gian theo dõi và dữ liệu đã tới đủ chưa?
4. **Lập chuỗi và nhật ký bối cảnh.** Ghi các mốc thay đổi/sự kiện có nguồn; chưa có thì đánh dấu cần xác minh.
5. **Xem cơ cấu.** Chọn nhóm có ý nghĩa từ đầu vào/quy trình và giữ số quan sát.
6. **Tính số thô và trong nhóm.** Nếu cần chuẩn hóa, chọn cơ cấu tham chiếu có lý do và ghi rõ câu hỏi.
7. **Xem yếu tố gây nhiễu.** Phân biệt có trước, đồng thời và trung gian; không điều chỉnh mọi biến.
8. **Chọn thiết kế đánh giá.** Khi cần quy nguyên nhân, xác định dữ liệu, giả định và chuyên môn phải bổ sung.
9. **Kiểm tra độ nhạy phù hợp.** Công khai lựa chọn và kết quả khác nhau có ý nghĩa.
10. **Viết kết luận và việc tiếp theo.** Tách quan sát, điều chỉnh, giới hạn và trách nhiệm xác minh.

Không cần thực hiện mọi phương pháp cho mọi câu hỏi. Nếu số đo còn sai định nghĩa, bước tiếp theo là giải quyết định nghĩa/nguồn, chưa phải chạy mô hình phức tạp hơn.

### 10.2. Mẫu hồ sơ so sánh

| Mục | Nội dung |
|---|---|
| Câu hỏi | Mô tả, so trong cơ cấu cố định hay đánh giá tác động? |
| Thay đổi đang xét | Thành phần, phạm vi, thời điểm và cơ chế dự kiến |
| Chỉ số | Định nghĩa/phiên bản, nguồn, đơn vị, tử số-mẫu số hoặc hai mốc |
| Hai tập/kỳ | Cách chọn, mốc chốt, độ dài theo dõi và mức bao phủ |
| Lịch | Pha chu kỳ, ngày hoạt động và sự kiện có căn cứ |
| Cơ cấu | Nhóm, lý do chọn, số quan sát và phần chưa xác định |
| Bối cảnh | Nguồn lực, tải, phụ thuộc, thay đổi đồng thời, chất lượng ghi nhận |
| Phân tích | Số thô, số trong nhóm, trọng số và phương pháp nếu dùng |
| Giả định | Điều cần đúng để diễn giải kết quả theo mục tiêu |
| Độ nhạy | Những lựa chọn có lý do đã xem và kết quả |
| Giới hạn | Điều chưa kiểm soát, chưa biết hoặc không thể suy rộng |
| Kết luận/việc tiếp | Mức kết luận, dữ liệu cần thêm, người tiếp nhận theo cơ chế thực tế |

Không điền người quyết định hoặc mức chấp nhận lỗi theo suy đoán. Một hồ sơ phân tích tốt không tự cho phép triển khai, thay nguồn hoặc sửa dữ liệu thật.

### 10.3. Đầu ra có ích hơn một con số phần trăm

Có thể bàn giao:

- Bảng tính số thô và các nhóm, kèm số quan sát.
- Quy tắc chọn phạm vi/nhóm và phiên bản chỉ số.
- Nhật ký bối cảnh và nguồn xác nhận.
- Bảng cơ cấu tham chiếu và phép chuẩn hóa.
- Câu hỏi nguyên nhân còn mở và thiết kế cần bổ sung.
- Hồ sơ phát hiện nghiệp vụ/dữ liệu cần xử lý độc lập.

Không cần tạo nhiều tài liệu trùng nhau. Mục tiêu là người khác truy được từ kết luận tới dữ kiện và hiểu giới hạn sử dụng.

## 11. Áp dụng vào các tình huống độc lập

### 11.1. Hoàn tiền: đổi tỷ trọng thử lại có thể đổi mẫu số kỹ thuật

Dữ kiện riêng:

- Đơn **900.000 đồng**.
- Hai yêu cầu hoàn nghiệp vụ riêng **300.000** và **200.000 đồng**.
- Yêu cầu thứ hai truyền hai lần.

Tổng hoàn duy nhất **500.000 đồng**, còn **400.000 đồng**. Lần truyền lại không tạo yêu cầu thứ ba.

Khi so trước/sau cơ chế hoàn:

| Câu hỏi | Điều cần giữ |
|---|---|
| Số yêu cầu nghiệp vụ | Hai yêu cầu riêng, không dùng số lần truyền làm mẫu số |
| Tỷ lệ tác động trùng | Cần nguồn xác minh tác động, không chỉ log truyền trùng |
| Thời gian xử lý | Cần cùng mốc đầu/cuối và cách xử lý đang dở/chưa biết |
| Cơ cấu | Giá trị, loại công việc hoặc mức thử lại chỉ dùng khi có nguồn và định nghĩa |
| Thay đổi đồng thời | Cơ chế phản hồi, bên xử lý hoặc cách ghi nhận có đổi không? |

Một kỳ có nhiều lần thử lại hơn có thể làm tỷ lệ theo lần truyền thay đổi mà kết quả theo yêu cầu không đổi. Ngược lại, khử trùng quá rộng có thể gộp nhầm hai yêu cầu mới; cần theo dõi cả tác động trùng và yêu cầu hợp lệ bị bỏ.

Không dùng SUM(DISTINCT số tiền) làm nhận diện yêu cầu: hai yêu cầu mới có thể cùng giá trị. Không tự gán nguyên nhân tăng thử lại cho mùa vụ hoặc triển khai khi chưa có chứng cứ. Dữ kiện chưa cho khóa kỹ thuật/hợp đồng thử lại; cần làm rõ, không mượn khóa giao hàng.

### 11.2. Giao hàng: thứ tự tiếp nhận và lịch nghiệp vụ là hai chuyện

Dữ kiện riêng: sự kiện API có thể **sai thứ tự, gửi trùng hoặc thất lạc**; đối soát theo **mã vận đơn + mã sự kiện**.

Khi so một giai đoạn mới với giai đoạn trước, kiểm tra:

- Đơn vị là lần nhận hay sự kiện duy nhất theo khóa ghép.
- Phạm vi nguồn và mốc bao phủ của từng kỳ.
- Cơ cấu bên gửi/loại sự kiện hoặc vận đơn có căn cứ có đổi không.
- Dữ liệu kỳ sau có còn tới muộn chưa đủ.
- Quy tắc tính trạng thái và cách ghi nhận có thay đổi không.

Không chọn bản tới sau làm trạng thái cuối khi chưa có quy tắc thứ tự. Các mã sự kiện không tự mang nghĩa thứ tự. Một sự kiện vắng ở đích không tự là chưa xảy ra ở nguồn.

Nếu kỳ mới chưa nhận đủ dữ liệu mà báo “ít lỗi hơn”, cần xem chất lượng/mức quan sát trước. Nếu tỷ lệ truyền lặp tăng nhưng tác động trùng không tăng, đó là hai số khác nhau; chưa thể gọi chất lượng nghiệp vụ xấu hơn chỉ từ lần truyền.

Bài chưa có trạng thái, SLA, cơ chế phát lại hoặc mùa vụ giao hàng thật. Không tự thêm để hoàn tất một kết luận trước/sau.

### 11.3. Hai CRM: người dùng thí điểm có thể khác từ đầu

Fit-Gap so sánh **hai phương án CRM**. Chưa có quyết định chọn phương án hoặc số liệu sử dụng thật, nên không tự xếp hạng hay tuyên bố hiệu quả của một CRM.

Trong giả định một phương án được thí điểm, nhóm đầu tiên có thể được chọn theo năng lực hoặc tính sẵn sàng. Nếu muốn so với nhóm chưa dùng, cần xác minh cách chọn, số liệu trước, loại công việc, nguồn và mức hỗ trợ. Không tự coi nhóm thí điểm và nhóm đối chiếu tương đương.

Số đăng nhập tăng có thể do người dùng mới được mở quyền, nhịp làm việc hoặc nhập bù; nó chưa tự chứng minh công việc tốt hơn. Điểm Fit-Gap là dữ liệu lựa chọn phương án, không thay KPI vận hành sau triển khai.

### 11.4. Ba hồ sơ nhà cung cấp: mẫu số không được thay bằng cách bỏ sàng lọc

Bài lựa chọn nhà cung cấp có **ba hồ sơ độc lập với hai CRM**. Bên **chưa chứng minh đủ điều kiện phải bị loại trước chấm điểm** trong phạm vi đang xét.

Nếu so tốc độ xử lý hoặc tỷ lệ hoàn thành giữa các vòng, cần biết:

- Tiêu chí/phiên bản có giống nhau không.
- Hồ sơ đã đủ điều kiện, chưa chứng minh hoặc không đạt được phân loại ra sao.
- Chất lượng hồ sơ đầu vào và công việc bổ sung có khác không.
- Mốc bắt đầu/kết thúc của quy trình đánh giá có cùng nghĩa không.

Không đưa hồ sơ chưa đủ vào chấm để tăng số hoàn thành. Không chỉ nhìn bảng điểm rồi bỏ khỏi mẫu mọi hồ sơ bị loại khi câu hỏi đang xem toàn bộ quá trình sàng lọc. Cần định nghĩa rõ đang đo tập nào.

Mùa vụ hoặc cơ cấu không làm điểm cao bù điều kiện bắt buộc. Ba hồ sơ không phải ba CRM và không cộng với hai phương án thành năm đối tượng chung.

## 12. Những sai lầm dễ gặp

| Sai lầm | Vì sao dễ sai? | Cách làm phù hợp |
|---|---|---|
| Chỉ so một mốc trước với một mốc sau | Có thể trộn lịch và sự kiện riêng | Xem chuỗi, pha lịch và bối cảnh |
| Gọi mọi cao điểm là mùa vụ | Chưa chứng minh nhịp lặp | Thu đủ chu kỳ và nguồn nghiệp vụ |
| Lấy trung bình các trung bình khác mẫu số | Sai trọng số theo phiếu | Dùng số phiếu/mẫu số phù hợp |
| Số chung giảm thì nói mọi nhóm tốt hơn | Cơ cấu có thể đổi hướng | Báo kết quả từng nhóm và tỷ trọng |
| Chọn trọng số sau khi thấy kết quả | Có thể chọn số thuận lợi | Nêu trước mục đích và cơ cấu tham chiếu |
| Phân nhóm theo cấp đã giao để đánh giá sai cấp | Hành vi sai có thể đổi nhóm | Dùng đầu vào/nhánh có căn cứ khi phù hợp |
| Thêm mọi biến vào mô hình | Có thể điều chỉnh mất cơ chế tác động | Phân biệt gây nhiễu, trung gian và câu hỏi |
| Hai nhóm có số trước giống nhau thì gọi đối chứng tốt | Chưa biết xu hướng và cách chọn | Xem nhiều mốc, cơ cấu, nguồn và lan truyền |
| Có nhóm đối chiếu thì gọi mọi chênh lệch là nhân quả | Giả định có thể không đúng | Nêu thiết kế và giới hạn |
| Chỉ giữ phiếu đã hoàn tất | Bỏ phần đang chờ lâu | Báo tập mở/chưa biết và thời gian theo dõi |
| Xóa điểm bất thường sau khi thấy số | Có thể loại tác động thật | Giữ nguồn, lý do và phân tích phù hợp |
| Điều chỉnh để che sai nghiệp vụ | Tốc độ/lịch không bù quy tắc | Ghi và xử lý phát hiện độc lập |
| Đổi định nghĩa giữa kỳ | Không còn so cùng khái niệm | Phiên bản hóa hoặc tính lại có căn cứ |
| Phép chuẩn hóa được gọi là dự báo thực tế | Nhầm câu hỏi của số tổng hợp | Nêu cơ cấu giả định và giữ số quan sát |

## 13. Bài tập thực hành

Các bài dưới đây dùng dữ kiện giả lập. Mỗi bộ số được ghi độc lập; không cộng dồn các tập. Hãy làm trước khi xem mục 14.

### Bài 1. Chọn điều cần kiểm tra trước khi giải thích

Nhóm báo “hệ mới giảm chờ 62,5%” vì so thứ Hai của kỳ A là 40 phút với thứ Sáu của kỳ B là 15 phút. Bảng đủ của bài tập:

| Ngày | A | B |
|---|---:|---:|
| Thứ Hai | 40 | 30 |
| Thứ Ba | 20 | 15 |
| Thứ Tư | 20 | 15 |
| Thứ Năm | 20 | 15 |
| Thứ Sáu | 20 | 15 |

Mỗi ô có 10 phiếu, mọi khoảng hoàn tất và cùng định nghĩa. Chưa có chu kỳ khác hoặc bằng chứng bối cảnh.

Hãy:

1. Tính mức giảm theo cách chọn hai ngày và mức giảm trung bình cả kỳ.
2. Nêu vấn đề của câu “hệ mới giảm 62,5%”.
3. Có đủ chứng minh mùa vụ ổn định hoặc tác động nhân quả chưa?
4. Nêu ba nhóm dữ kiện cần bổ sung.

### Bài 2. Phân tầng và chuẩn hóa thời gian

Dùng riêng tập thời gian mục 6:

- D dưới 20 triệu: A có 10 phiếu, trung bình 2 phút; B có 90 phiếu, trung bình 3 phút.
- T từ 20 triệu: A có 90 phiếu, trung bình 20 phút; B có 10 phiếu, trung bình 25 phút.

Mọi phiếu tiền nguyên dương, đủ chứng từ và đủ mốc chờ trong tập này.

Hãy:

1. Tính trung bình chung A/B.
2. Nêu thay đổi trong từng nhóm.
3. Chuẩn hóa theo trọng số D/T = 10%/90%.
4. Tính thêm với D/T = 50%/50% và giải thích vì sao độ lớn khác.
5. Viết kết luận tách số quan sát, số chuẩn hóa và giới hạn nguyên nhân.
6. Nếu kỳ B không có phiếu T thì có được dùng trung bình T bằng 0 không?

### Bài 3. Tỷ lệ và nhánh đúng bằng ngưỡng

Dùng riêng tập tỷ lệ mục 6.6:

- D: A sai 2/100; B sai 27/900.
- T: A sai 90/900; B sai 15/100.

Tất cả tiền hợp lệ, đủ chứng từ và có cấp giao đầu đã xác minh. Một phiếu đúng 20.000.000 VND phải thuộc T.

Hãy:

1. Tính tỷ lệ chung và thay đổi theo điểm phần trăm.
2. Tính tỷ lệ từng nhóm và số chuẩn hóa theo 10%/90%.
3. Giải thích vì sao không phân nhóm chỉ theo cấp đã giao.
4. Có được nói số B 4,2% sai công thức không?
5. Có được coi các tỷ lệ này là mức sai được phép không?

### Bài 4. Phân loại yếu tố và đánh giá nhóm đối chiếu

Dữ kiện giả lập:

- Nhóm có nhiều người thành thạo được chọn thí điểm trước; năng lực này đã có trước giải pháp.
- Giải pháp được kỳ vọng làm công việc hiển thị rõ hơn trong hàng đợi, rồi giúp bắt đầu sớm hơn.
- Cùng thời điểm, một hệ phụ thuộc thay cách cung cấp dữ liệu cho riêng nhóm thí điểm.
- Nguồn báo cáo cũng bắt đầu ghi mốc bắt đầu theo cách mới.
- Nhóm nhận thay đổi: chờ trước 20, sau 12 phút.
- Nhóm đối chiếu: trước 15, sau 11 phút.
- Chưa có chuỗi nhiều mốc trước, chưa biết cơ cấu và mức dữ liệu thiếu.

Hãy:

1. Phân biệt yếu tố có trước, trung gian giả thuyết, thay đổi đồng thời và thay đổi đo.
2. Tính chênh lệch của chênh lệch.
3. Nêu giả định/dữ kiện còn thiếu trước khi diễn giải như tác động.
4. Vì sao không “kiểm soát hết” bằng cách đưa tất cả trường vào một mô hình?
5. Viết một câu kết luận có giới hạn.

### Bài 5. Giữ định nghĩa và các tình huống độc lập

**a. Phê duyệt:** dùng V01–V07 ở mục 4.4. Nêu tỷ lệ sai trên phần đủ bằng chứng, mức xác minh cấp đầu, chờ hoàn tất, mở/chưa biết và vi phạm riêng. Giải thích vì sao không gán thiếu mốc thành 0 để so kỳ.

**b. Hoàn tiền:** đơn 900.000 đồng, hai yêu cầu riêng 300.000 và 200.000, yêu cầu thứ hai truyền hai lần. Nêu tổng/còn, đơn vị đếm và vì sao đổi tỷ trọng thử lại có thể làm tỷ lệ theo lần truyền đổi mà kết quả theo yêu cầu chưa đổi.

**c. Giao hàng:** khóa mã vận đơn + mã sự kiện; sự kiện có thể sai thứ tự, trùng hoặc thất lạc. Nêu ba kiểm tra trước khi nói kỳ sau ít lỗi hơn chỉ từ số nhận ở đích.

**d. CRM/nhà cung cấp:** nêu vì sao hai phương án CRM không phải ba hồ sơ nhà cung cấp; và vì sao chưa chứng minh điều kiện bắt buộc không được vào chấm dù muốn tăng tốc xử lý.

## 14. Gợi ý tự đối chiếu

### Bài 1

Chọn hai ngày:

```text
(40 − 15)/40 = 62,5% giảm so với 40
```

Trung bình mỗi kỳ, do số phiếu mỗi ô bằng nhau:

```text
A = (40 + 20 + 20 + 20 + 20)/5 = 24 phút
B = (30 + 15 + 15 + 15 + 15)/5 = 18 phút
Giảm = 6 phút; 6/24 = 25%
```

Cách chọn thứ Hai A và thứ Sáu B trộn khác biệt lịch với chênh lệch kỳ. Phép 62,5% đúng số học cho hai giá trị nhưng câu gắn “hệ mới” đã quy nguyên nhân vượt dữ kiện.

Chưa đủ chu kỳ để xác lập mùa vụ ổn định, cũng chưa có thiết kế/bối cảnh đủ cho tác động nhân quả. Cần bổ sung:

- Chuỗi nhiều mốc/chu kỳ cùng định nghĩa và pha lịch.
- Khối lượng, cơ cấu đầu vào, mức quan sát và dữ liệu thiếu.
- Thay đổi đồng thời về nguồn lực, quy trình, hệ phụ thuộc hoặc cách đo, có nguồn xác minh.

Không gọi 25% của số tuần trong mẫu là tác động đã xác định của giải pháp.

### Bài 2

Số chung:

```text
A = (10 × 2 + 90 × 20)/100 = 18,2 phút
B = (90 × 3 + 10 × 25)/100 = 5,2 phút
```

Trong nhóm, D tăng **2 → 3**, tức **+1 phút**; T tăng **20 → 25**, tức **+5 phút**.

Chuẩn hóa 10%/90%:

```text
A = 18,2 phút
B = 0,1 × 3 + 0,9 × 25 = 22,8 phút
B − A = +4,6 phút
```

Chuẩn hóa 50%/50%:

```text
A = 11 phút
B = 14 phút
B − A = +3 phút
```

Hai cơ cấu tham chiếu đặt trọng số khác nhau lên các mức nhóm, nên độ lớn khác. Chúng đều cho hướng xấu hơn vì mỗi nhóm đều tăng.

Kết luận có thể là:

> Số quan sát toàn tập giảm từ 18,2 xuống 5,2 phút do có thay đổi lớn về tỷ trọng hai nhóm, trong khi trung bình mỗi nhóm đều cao hơn. Với cơ cấu cố định 10%/90%, số tổng hợp B là 22,8 so với 18,2 phút ở A. Kết quả này hỗ trợ nhìn phần khác biệt theo cùng cơ cấu đã chọn, chưa tách mùa vụ, nguồn lực và các giải thích khác để quy nguyên nhân cho giải pháp.

Nếu B không có T, chưa có mức nhóm T của B để dùng trong chuẩn hóa bao gồm T. Không gán 0. Cần dữ liệu khác có căn cứ, thiết kế khác hoặc giới hạn câu hỏi/phạm vi so sánh và nêu rõ phần không biết.

### Bài 3

Tỷ lệ nhóm:

- D: **2% → 3%**, tăng **1 điểm phần trăm**.
- T: **10% → 15%**, tăng **5 điểm phần trăm**.

Tỷ lệ chung:

```text
A = (2 + 90)/(100 + 900) = 92/1.000 = 9,2%
B = (27 + 15)/(900 + 100) = 42/1.000 = 4,2%
B − A = −5 điểm phần trăm
```

Theo cơ cấu 10%/90%:

```text
A = 0,1 × 2% + 0,9 × 10% = 9,2%
B = 0,1 × 3% + 0,9 × 15% = 13,8%
B − A = +4,6 điểm phần trăm
```

Nếu phân nhóm theo cấp giao, chính giao sai có thể đưa phiếu vào nhóm khác. Nhánh đầu vào từ 20 triệu phải gồm đúng 20.000.000 VND; không để phiếu đó sang D vì đã giao trưởng bộ phận.

Số 4,2% đúng công thức cho cơ cấu B trong tập. Điều chưa đúng là suy từ nó rằng từng nhánh tốt hơn hoặc giải pháp làm giảm sai. Tình huống không cho ngưỡng sai được phép; các số là quan sát giả lập, không phải mục tiêu/SLA.

### Bài 4

| Dữ kiện | Vai trò cần xem |
|---|---|
| Năng lực thành thạo có trước và ảnh hưởng chọn thí điểm | Yếu tố gây nhiễu tiềm năng |
| Công việc hiển thị rõ hơn sau giải pháp | Trung gian trong cơ chế giả thuyết |
| Hệ phụ thuộc đổi riêng cho thí điểm cùng lúc | Giải thích thay thế/thay đổi đồng thời cần xác minh |
| Nguồn bắt đầu ghi mốc theo cách mới | Thay đổi đo; cần kiểm tra còn cùng khái niệm không |

Phép tính:

```text
(12 − 20) − (11 − 15) = −4 phút
```

Cần thêm dữ liệu về nhiều mốc trước, xu hướng phản thực tế có thể song song, cách chọn nhóm, cơ cấu, định nghĩa/mức xác minh, thay đổi riêng và ảnh hưởng lan truyền. Chưa có chuỗi trước nên hai mốc không tự kiểm tra được giả định xu hướng.

Không đưa tất cả biến vào rồi coi đã kiểm soát hết: một biến có thể là trung gian của tác động cần đo, một biến chỉ được biết sau kết quả, hoặc là thay đổi đo chưa được giải quyết. Mô hình còn cần đúng đặc tả và dữ liệu; không tự loại yếu tố không quan sát.

Câu kết luận:

> Nhóm nhận thay đổi có mức giảm quan sát lớn hơn nhóm đối chiếu 4 phút theo công thức chênh lệch của chênh lệch; chưa đủ căn cứ diễn giải là tác động riêng của giải pháp vì cách chọn nhóm, thay đổi đồng thời và cách ghi mốc còn chưa được làm rõ.

### Bài 5

**a. Phê duyệt**

- Đủ điều kiện nghiệp vụ: V01–V04/V07, **5 phiếu**.
- Đủ bằng chứng cấp đầu: V01–V04, **4 phiếu**.
- V02 sai: **1/4 = 25%**.
- Mức xác minh cấp đầu: **4/5**; V07 còn chưa biết.
- Chờ hoàn tất: **6 và 4 phút**, trung bình **5 phút trên 2 phiếu**.
- V03 mở **40 phút**; V04/V07 chưa đủ dữ kiện chờ.
- V05 vi phạm chứng từ, V06 vi phạm tiền, báo riêng.

Gán thiếu mốc thành 0 đổi nghĩa chưa biết thành thời gian biết, kéo số xuống và làm hai kỳ có mức quan sát khác nhau trông như tương đương. Cần giữ phần chưa biết và điều tra nguồn.

**b. Hoàn tiền**

Tổng duy nhất **500.000 đồng**, còn **400.000 đồng**. Hai yêu cầu nghiệp vụ, ba lần truyền trong dữ kiện; không có khoản thứ ba chỉ vì truyền lặp. Bản sao cũng không tạo khoản mới.

Nếu một kỳ có nhiều thử lại, số lần truyền tăng dù yêu cầu và tác động duy nhất giữ nguyên. Tỷ lệ tính theo lần truyền trả lời câu hỏi khác tỷ lệ theo yêu cầu. Cần khóa/nguồn nhận diện thực tế và tác động, không khử trùng bằng số tiền.

**c. Giao hàng**

Trước khi nói ít lỗi hơn cần kiểm tra ít nhất:

- Phạm vi nguồn, khóa ghép, sự kiện duy nhất và lần nhận có được phân biệt không.
- Mức bao phủ/mốc chốt: kỳ sau đã nhận/áp dụng đủ chưa, có khóa còn chưa đối soát không.
- Cơ cấu, quy tắc trạng thái/thứ tự và nguồn đo có đổi không.

Ít bản nhận ở đích có thể là thiếu dữ liệu. Nhiều truyền lặp không tự chứng minh nhiều tác động trùng. Chưa có quy tắc trạng thái thì không tự lấy bản nhận cuối làm đúng.

**d. CRM và nhà cung cấp**

Hai CRM thuộc Fit-Gap phương án; ba hồ sơ thuộc lựa chọn nhà cung cấp độc lập. Chúng có đối tượng, mục tiêu và căn cứ khác nhau, không tạo một mẫu số chung.

Nhà cung cấp chưa chứng minh đủ điều kiện phải bị loại trước chấm trong phạm vi đang xét. Tăng tốc hoặc tăng số chấm không làm điều kiện đó biến mất; điểm cao không bù. Nếu có bổ sung theo cơ chế thực tế, cần xác minh hoàn tất trước chấm.

## 15. Checklist trước khi kết luận về biến động

- [ ] Câu hỏi đang là mô tả, so tương đương hay đánh giá tác động?
- [ ] Chỉ số và nguồn giữ cùng ý nghĩa giữa kỳ/nhóm?
- [ ] Đơn vị đếm, đầu vào, mốc và lịch sử có căn cứ?
- [ ] Phần đang mở, thiếu dữ kiện và mức xác minh được báo riêng?
- [ ] Kỳ sau có thời gian theo dõi và mức dữ liệu bao phủ phù hợp?
- [ ] Có chuỗi nhiều mốc để xem xu hướng và nhịp lặp?
- [ ] Pha lịch và các sự kiện được xác nhận, không tự giả định?
- [ ] Số ngày hoạt động/ngày đặc biệt có được xem xét khi liên quan?
- [ ] Cơ cấu và số quan sát từng nhóm đã được báo?
- [ ] Nhóm được xác định từ căn cứ phù hợp, không chỉ từ kết quả sau thay đổi?
- [ ] Trung bình/tỷ lệ chung dùng trọng số và mẫu số đúng?
- [ ] Nếu chuẩn hóa, cơ cấu tham chiếu và lý do được ghi?
- [ ] Nhóm không có dữ liệu không bị điền 0?
- [ ] Số quan sát thật và số chuẩn hóa được phân biệt?
- [ ] Có nhật ký thay đổi đồng thời và nguồn xác nhận?
- [ ] Gây nhiễu tiềm năng, trung gian và lỗi đo được tách?
- [ ] Không đưa mọi biến vào điều chỉnh mà thiếu câu hỏi nhân quả?
- [ ] Nhóm đối chiếu có căn cứ về lựa chọn, xu hướng và lan truyền?
- [ ] Giả định phương pháp được nêu cùng phần chưa kiểm tra?
- [ ] Độ nhạy được xem bằng các lựa chọn có lý do, không chọn kết quả thuận lợi?
- [ ] Vi phạm nghiệp vụ vẫn được ghi nhận dù nguyên nhân chưa rõ?
- [ ] Kết luận không vượt phạm vi và mức bằng chứng?
- [ ] Mục tiêu/SLA/thẩm quyền chưa có không bị tự bổ sung?

Checklist hỗ trợ chuẩn bị phân tích, không tự xác nhận một mô hình, kết quả nhân quả hoặc quyền thay đổi vận hành thật.

## Tài liệu tham khảo

- [NIST — Seasonality](https://www.itl.nist.gov/div898/handbook/pmc/section4/pmc443.htm): tham khảo cách nhận diện tính định kỳ và xem chuỗi theo thời gian/pha mùa.
- [GOV.UK — Magenta Book Annex A, Analytical methods for use within an evaluation](https://www.gov.uk/government/publications/the-magenta-book/magenta-book-annex-a-analytical-methods-for-use-within-an-evaluation-html): tham khảo thiết kế đánh giá và giả định của difference-in-differences ở mục A2.7.
- Quy tắc tiền/chứng từ, dữ kiện hoàn tiền, hai CRM, ba hồ sơ nhà cung cấp và khóa đối soát giao hàng là dữ kiện học tập được cung cấp cho module. Các chuỗi số, trọng số, nhóm đối chiếu và bối cảnh bổ sung trong bài là giả lập; không phải lịch mùa vụ, chính sách hoặc bằng chứng tác động thực tế.
