# Phân biệt tương quan, quan hệ nhân quả và yếu tố gây nhiễu

> **Trọng tâm bài học:** Phân biệt tín hiệu hành vi quan sát được với tác động của một thay đổi sản phẩm, đặc biệt khi cơ cấu người dùng làm kết quả gộp đảo chiều. **Nguyên tắc cốt lõi:** Trước khi ưu tiên hoặc mở rộng tính năng, hãy xác định can thiệp, đối chứng và nguyên nhân chung có thể giải thích chênh lệch; chỉ kết luận trong phạm vi thiết kế kiểm chứng cho phép.

## Mục tiêu học tập

Trong quản lý sản phẩm, phân tích hành vi thường bắt đầu từ một quan sát: người dùng làm hành động X có khả năng quay lại, trả tiền hoặc giới thiệu sản phẩm cao hơn. Nhưng quyết định đưa X lên lộ trình phát triển cần trả lời một câu hỏi khác: **nếu chủ động thay đổi sản phẩm để tác động đến X, kết quả có thay đổi không?**

Sau bài học này, bạn có thể:

- Phân biệt một mối liên hệ trong dữ liệu với tác động của một can thiệp.
- Nhận diện yếu tố gây nhiễu, nhân quả ngược và một số thiên lệch chọn mẫu phổ biến.
- Đọc một bảng phân tích hành vi mà không biến chênh lệch giữa các nhóm thành kết luận nhân quả.
- Chọn cách kiểm chứng phù hợp trước khi ưu tiên tính năng, thay đổi định vị hoặc mở rộng một thử nghiệm.
- Trình bày kết quả theo đúng mức độ bằng chứng, gắn với quyết định sản phẩm cụ thể.

## 1. Ba khái niệm, ba câu hỏi khác nhau

| Khái niệm | Câu hỏi trả lời | Ví dụ trong sản phẩm | Điều chưa thể kết luận |
|---|---|---|---|
| Tương quan hoặc mối liên hệ | X và Y có cùng biến thiên hoặc khác biệt có hệ thống không? | Người dùng hoàn thành hướng dẫn có tỷ lệ quay lại cao hơn | Hướng dẫn là nguyên nhân khiến họ quay lại |
| Quan hệ nhân quả | Nếu can thiệp làm X thay đổi, Y có thay đổi so với tình huống không can thiệp không? | Cung cấp phiên bản hướng dẫn mới làm tăng tỷ lệ quay lại | Tác động sẽ giữ nguyên ở mọi nhóm, mọi thời điểm và mọi cách triển khai |
| Yếu tố gây nhiễu | Có yếu tố nào là nguyên nhân chung của X và Y, làm sai lệch cách đọc quan hệ giữa chúng không? | Kinh nghiệm trước đó ảnh hưởng cả việc dùng hướng dẫn lẫn khả năng tiếp tục sử dụng | Chỉ cần phân nhóm theo một biến là đã loại bỏ mọi thiên lệch |

Trong cách nói thông thường, “tương quan” thường được dùng rộng cho mọi mối liên hệ quan sát được. Trong thống kê, hệ số tương quan là một thước đo cụ thể. Đừng nhầm hai cách dùng này: một bảng tỷ lệ chuyển đổi cũng cho thấy mối liên hệ, dù không tính hệ số tương quan.

**Nguyên tắc làm việc:** dùng mối liên hệ để phát hiện tín hiệu, xây giả thuyết và dự đoán; dùng thiết kế kiểm chứng nhân quả để đánh giá một hành động có tạo ra giá trị hay không. Phân biệt giữa liên hệ và nguyên nhân này cũng được trình bày trong [NIST: Experiments and Experimental Design](https://www.itl.nist.gov/div898/handbook/ppc/section1/ppc136.htm).

## 2. Tương quan cho biết điều gì?

### 2.1. Các dạng quan sát thường gặp

Một PM có thể bắt gặp:

- Người dùng tạo nhiều dự án hơn có tỷ lệ gia hạn cao hơn.
- Những nhóm mời thêm thành viên có mức sử dụng hằng tuần cao hơn.
- Người dùng bật thông báo quay lại thường xuyên hơn.
- Số lượt mở ứng dụng và doanh thu cùng tăng theo tuần.

Những quan sát này hữu ích. Chúng có thể chỉ ra một phân khúc đáng nghiên cứu, một hành vi dự báo rời bỏ hoặc một giả thuyết về giá trị cốt lõi. Tuy nhiên, chúng chưa trả lời được liệu ép người dùng tạo thêm dự án, mời đồng đội hay bật thông báo có làm kết quả tốt lên không.

Ví dụ, người có nhu cầu công việc thật sự thường vừa tạo nhiều dự án vừa sẵn sàng gia hạn. Tăng số dự án bằng cách tự động tạo dự án rỗng có thể làm chỉ số tăng nhưng không tạo thêm nhu cầu hay giá trị.

### 2.2. Hệ số tương quan không phải hệ số tác động

Với hai biến số, hệ số tương quan Pearson đo mức độ liên hệ tuyến tính:

```text
r(X, Y) = Cov(X, Y) / [SD(X) × SD(Y)]
-1 ≤ r ≤ 1
```

- Giá trị dương: X lớn thường đi cùng Y lớn.
- Giá trị âm: X lớn thường đi cùng Y nhỏ.
- Giá trị gần 0: ít bằng chứng về liên hệ tuyến tính trong dữ liệu đang xét.

Các giới hạn cần nhớ:

1. `r = 0` không có nghĩa là không có quan hệ. Quan hệ hình chữ U có thể có tương quan tuyến tính gần 0.
2. Điểm ngoại lệ có thể làm thay đổi mạnh hệ số.
3. Hệ số không cho biết chiều nhân quả.
4. Hệ số không cho biết tăng X thêm một đơn vị sẽ làm Y thay đổi bao nhiêu.
5. Tương quan trên dữ liệu gộp có thể rất khác tương quan trong từng phân khúc.

Với hành vi có/không như hoàn thành hướng dẫn và quay lại ngày 7, bảng tỷ lệ thường dễ diễn giải hơn một hệ số duy nhất. Khi đọc bảng, luôn xem mẫu số, cửa sổ thời gian và định nghĩa sự kiện.

## 3. Nhân quả là câu hỏi về một can thiệp và một đối chứng

### 3.1. Hai tương lai của cùng một người dùng

Giả sử bạn muốn biết phiên bản hướng dẫn mới có giúp người dùng quay lại không. Về ý tưởng, cần so sánh hai kết quả của cùng một người:

- `Y(1)`: kết quả nếu người đó được cung cấp phiên bản mới.
- `Y(0)`: kết quả nếu người đó được cung cấp phiên bản hiện tại.

Tác động với người đó là `Y(1) - Y(0)`. Nhưng trong cùng một hoàn cảnh, bạn chỉ quan sát được một kết quả. Kết quả còn lại là **phản thực**: điều đã có thể xảy ra nhưng không được quan sát.

Vì không thể quan sát cả hai tương lai cho cùng một người tại cùng thời điểm, ta cần thiết kế nhóm đối chứng để ước lượng kết quả phản thực ở cấp nhóm. Tác động trung bình có thể được biểu diễn:

```text
ATE = E[Y(1) - Y(0)]
```

Nếu Y là biến quay lại có/không, ATE được diễn giải thành chênh lệch xác suất, thường báo cáo bằng điểm phần trăm.

### 3.2. “Người dùng làm X” khác “sản phẩm cung cấp X”

Hai câu hỏi sau không tương đương:

- Người tự hoàn thành hướng dẫn có quay lại nhiều hơn không?
- Việc cung cấp hướng dẫn mới có làm người dùng quay lại nhiều hơn không?

Câu đầu so sánh các nhóm tự hình thành từ hành vi. Người có động lực, thời gian hoặc nhu cầu cao hơn có thể dễ hoàn thành hướng dẫn hơn ngay từ đầu.

Câu thứ hai đánh giá một thay đổi mà đội sản phẩm có thể triển khai. Ngẫu nhiên hóa việc **cung cấp hướng dẫn mới** không đồng nghĩa ngẫu nhiên hóa việc **hoàn thành hướng dẫn**. Sau khi phân nhóm, hoàn thành hay không vẫn là một lựa chọn của người dùng.

Trước khi phân tích, hãy viết rõ:

> Với nhóm người dùng nào, thay phiên bản nào bằng phiên bản nào, tại thời điểm nào, sẽ làm chỉ số kết quả nào thay đổi trong bao lâu?

Câu hỏi càng cụ thể, khả năng chọn được thiết kế kiểm chứng đúng càng cao.

## 4. Yếu tố gây nhiễu: nguyên nhân chung bị bỏ sót

Gọi:

- A: hành vi hoặc mức tiếp xúc đang được nghiên cứu.
- Y: kết quả quan tâm.
- C: một nguyên nhân chung của A và Y.

Sơ đồ dưới đây mở rộng ba biến trên bằng động lực ban đầu U và công việc đầu tiên M để thấy cả nguyên nhân chung lẫn một cơ chế trung gian giả định:

```mermaid
flowchart LR
    C["C: Kinh nghiệm trước đăng ký"] --> A["A: Hoàn thành hướng dẫn"]
    C --> Y["Y: Quay lại D7"]
    U["U: Động lực ban đầu chưa đo"] --> A
    U --> Y
    A --> Y
    A --> M["M: Hoàn thành công việc đầu tiên"]
    M --> Y
```

Mọi mũi tên là giả thuyết về cơ chế, chưa phải bằng chứng. Đường đi `A ← C → Y` hoặc `A ← U → Y` có thể tạo ra mối liên hệ giữa A và Y ngay cả khi không có tác động nhân quả của A lên Y. M là biến trung gian giả định trên đường `A → M → Y`, không phải biến nền để tự động điều chỉnh; vai trò này được phân tích ở phần 7. Sơ đồ giúp nêu công khai những giả định cần kiểm tra.

### Ví dụ: cộng tác và gia hạn

Một nền tảng quản lý công việc quan sát thấy nhóm có nhiều thành viên gia hạn thường xuyên hơn. Những yếu tố gây nhiễu tiềm năng gồm:

- Quy mô tổ chức: tổ chức lớn vừa có nhiều thành viên vừa có ngân sách duy trì công cụ.
- Nhu cầu phối hợp: nhóm có quy trình cộng tác rõ ràng vừa mời người khác vừa khó rời sản phẩm.
- Mức độ triển khai ban đầu: nhóm được hỗ trợ thiết lập có thể vừa mời nhiều người vừa khai thác tốt hơn.

Vì vậy, từ dữ liệu này chưa thể kết luận rằng hiển thị lời nhắc mời thêm thành viên sẽ tăng gia hạn. Đó là một giả thuyết can thiệp cần kiểm chứng riêng.

### Dấu hiệu cần tìm

Hãy ưu tiên những biến có thể là nguyên nhân chung và đã tồn tại trước can thiệp: nhu cầu ban đầu, kinh nghiệm, nguồn thu hút, loại tài khoản, quy mô nhóm, thiết bị hoặc điều kiện tiếp cận sản phẩm.

Một biến không trở thành yếu tố gây nhiễu chỉ vì nó tương quan với A hoặc Y. Cần lý giải vai trò của nó trong quá trình hình thành hành vi và kết quả. Việc được ghi nhận trước can thiệp giúp tránh một số sai lầm, nhưng tự nó cũng không chứng minh biến đó là yếu tố gây nhiễu.

## 5. Sản phẩm mẫu: bản ghi quyết định về hướng dẫn và giữ chân

### 5.1. Bối cảnh và định nghĩa

Một ứng dụng quản lý công việc muốn quyết định có đầu tư làm hướng dẫn nhập môn nổi bật hơn hay không. Đội sản phẩm xem một cohort gồm **1.000 tài khoản mới**, mỗi tài khoản tương ứng một người dùng trong ví dụ giả định này.

Các định nghĩa:

- **Hoàn thành hướng dẫn:** thực hiện đủ ba bước hướng dẫn trong 24 giờ đầu kể từ đăng ký.
- **Không hoàn thành:** không đạt điều kiện trên, kể cả có bắt đầu nhưng dừng giữa chừng.
- **Quay lại D7:** tạo hoặc hoàn thành ít nhất một công việc trong khoảng từ giờ thứ 168 đến trước giờ thứ 192 kể từ đăng ký.
- **Kinh nghiệm trước đó:** người dùng khai báo khi đăng ký rằng đã hoặc chưa từng dùng ứng dụng quản lý công việc.
- Tất cả tài khoản trong bảng đã có đủ thời gian quan sát D7; tài khoản thử nghiệm nội bộ đã được loại theo quy tắc xác định trước.

Đây là dữ liệu quan sát minh họa, không phải kết quả từ một sản phẩm thực tế.

### 5.2. Bảng gộp dẫn đến một kết luận hấp dẫn

| Hành vi trong 24 giờ đầu | Số người dùng | Số quay lại D7 | Tỷ lệ quay lại D7 |
|---|---:|---:|---:|
| Hoàn thành hướng dẫn | 500 | 170 | 34% |
| Không hoàn thành | 500 | 330 | 66% |
| Tổng | 1.000 | 500 | 50% |

Chênh lệch quan sát là:

```text
34% - 66% = -32 điểm phần trăm
```

Nếu chỉ nhìn bảng này, đội sản phẩm có thể nói: “Hướng dẫn làm giảm giữ chân, hãy bỏ hướng dẫn.” Đây là kết luận vượt quá bằng chứng. Bảng chỉ nói hai nhóm khác nhau về kết quả, chưa nói nguyên nhân tạo ra khác biệt.

### 5.3. Phân tầng theo kinh nghiệm làm đảo chiều kết quả

| Kinh nghiệm khi đăng ký | Hoàn thành: quay lại / tổng | Tỷ lệ | Không hoàn thành: quay lại / tổng | Tỷ lệ |
|---|---:|---:|---:|---:|
| Chưa có kinh nghiệm | 80 / 400 | 20% | 10 / 100 | 10% |
| Đã có kinh nghiệm | 90 / 100 | 90% | 320 / 400 | 80% |
| Tổng | 170 / 500 | 34% | 330 / 500 | 66% |

Trong **mỗi nhóm kinh nghiệm**, người hoàn thành hướng dẫn lại có tỷ lệ quay lại cao hơn **10 điểm phần trăm**.

Nguyên nhân về mặt số học:

- Nhóm hoàn thành gồm 80% người chưa có kinh nghiệm, vốn có tỷ lệ quay lại thấp hơn trong bảng.
- Nhóm không hoàn thành gồm 80% người đã có kinh nghiệm, vốn có tỷ lệ quay lại cao hơn trong bảng.
- Tỷ lệ gộp vừa phản ánh khác biệt trong từng phân khúc vừa phản ánh cơ cấu phân khúc khác nhau.

Đây là một ví dụ của **nghịch lý Simpson**: xu hướng ở dữ liệu gộp có thể đảo chiều so với xu hướng trong các nhóm.

### 5.4. Chuẩn hóa cơ cấu giúp so sánh rõ hơn, nhưng chưa tự tạo ra nhân quả

Giả sử cơ cấu người dùng mục tiêu là 50% chưa có kinh nghiệm và 50% đã có kinh nghiệm. Áp cùng trọng số cho hai nhóm:

```text
Tỷ lệ chuẩn hóa của nhóm hoàn thành
= 0,5 × 20% + 0,5 × 90% = 55%

Tỷ lệ chuẩn hóa của nhóm không hoàn thành
= 0,5 × 10% + 0,5 × 80% = 45%

Chênh lệch chuẩn hóa = +10 điểm phần trăm
```

Đây là **chênh lệch mối liên hệ sau khi điều chỉnh theo biến kinh nghiệm đã đo**. Không được đổi câu thành “hoàn thành hướng dẫn làm giữ chân tăng 10 điểm phần trăm”. Động lực, độ phức tạp của công việc hoặc mức phù hợp với sản phẩm vẫn có thể khác nhau giữa hai nhóm.

Để đọc chênh lệch điều chỉnh như một tác động nhân quả còn cần những giả định mạnh, chẳng hạn đã kiểm soát đủ nguyên nhân chung quan trọng, các nhóm có khả năng nhận cả hai điều kiện, và can thiệp được định nghĩa nhất quán. Trong dữ liệu hành vi tự chọn, các giả định này thường khó bảo đảm hoàn toàn.

**Quyết định phù hợp:** chưa bỏ hướng dẫn, cũng chưa mở rộng dựa vào chênh lệch +10 điểm phần trăm. Dùng kết quả để hình thành giả thuyết về vai trò của kinh nghiệm và thiết kế phép kiểm chứng can thiệp.

### 5.5. Sản phẩm đầu ra: bản ghi quyết định gửi cuộc họp lộ trình

Bản ghi dưới đây là đầu ra hoàn chỉnh của vòng phân tích quan sát, không phải báo cáo thử nghiệm đã chạy. Các số liệu vẫn chỉ thuộc cohort giả định 1.000 tài khoản ở trên.

| Trường quyết định | Nội dung đã chốt trong bản ghi |
|---|---|
| Quyết định cần hỗ trợ | Giữ, bỏ hay đầu tư kiểm chứng hướng dẫn nhập môn cho tài khoản mới? |
| Phạm vi bằng chứng | Cohort 1.000 tài khoản, đã đủ cửa sổ D7; hành vi hoàn thành được người dùng tự chọn, không ngẫu nhiên hóa |
| Kết quả mô tả | Hoàn thành: 170/500 = 34%; không hoàn thành: 330/500 = 66%; chênh lệch gộp -32 điểm phần trăm |
| Kiểm tra cơ cấu | Trong từng nhóm kinh nghiệm, chênh lệch đều +10 điểm phần trăm; với cơ cấu mục tiêu 50/50, tỷ lệ chuẩn hóa là 55% và 45% |
| Diễn giải được phép | Kinh nghiệm là lời giải thích hợp lý cho việc đảo dấu ở bảng gộp; chênh lệch điều chỉnh vẫn là mối liên hệ, có thể còn gây nhiễu chưa đo |
| Hành động hiện tại | Giữ hướng dẫn hiện tại, chưa bỏ hoặc mở rộng từ bảng quan sát; ưu tiên nguồn lực để thiết kế thử nghiệm với người mới chưa có kinh nghiệm |
| Can thiệp đề xuất | So sánh hướng dẫn ba bước gắn với một công việc thật với hướng dẫn hiện tại; gán nhóm trước tiếp xúc, đo D7 theo định nghĩa đã khóa và theo dõi bỏ dở phiên đầu |
| Điều kiện để đổi quyết định | Chỉ xem xét mở rộng sau khi thử nghiệm đạt tiêu chuẩn chất lượng dữ liệu, có ước lượng đủ chính xác so với ngưỡng giá trị kinh doanh và không vi phạm ngưỡng chỉ số bảo vệ đã định trước; nếu chưa rõ thì chưa tuyên bố thành công |

**Kết luận dùng ngay:** “Chênh lệch D7 gộp đảo chiều khi xét kinh nghiệm ban đầu, nên chưa có cơ sở bỏ hướng dẫn từ bảng gộp. Đề xuất ưu tiên một thử nghiệm hướng dẫn gắn với công việc thật cho người mới chưa có kinh nghiệm, thay vì mở rộng ngay hoặc bỏ hoàn toàn.”

Trước khi chạy thử nghiệm đề xuất, đội cần hoàn thiện cỡ mẫu, thời hạn và các ngưỡng quyết định theo phần 8; bản ghi này chỉ phê duyệt hướng học hỏi tiếp, không thay thế kế hoạch thống kê.

### 5.6. Vì sao chọn thiết kế này và xử lý ngoại lệ

1. **Khóa cùng một cửa sổ quan sát:** tất cả tài khoản đều đã đủ D7, nên nhóm đăng ký muộn không bị tính nhầm thành không quay lại. Đây là điều kiện chất lượng trước khi so sánh tỷ lệ.
2. **Giữ cả bảng gộp và phân tầng:** bảng gộp phản ánh tình hình cohort hiện tại; phân tầng chỉ ra cơ cấu kinh nghiệm khác nhau. Không chọn một bảng chỉ vì dấu chênh lệch thuận với ý kiến có sẵn.
3. **Dùng cùng trọng số mục tiêu cho hai nhóm:** chuẩn hóa 50/50 trả lời phép so sánh ở cùng cơ cấu, tránh trộn cơ cấu mẫu với khác biệt trong tầng. Trọng số này là giả định mục tiêu của ví dụ, không phải cách biến dữ liệu tự chọn thành thử nghiệm.
4. **Tách hành vi khỏi can thiệp:** hoàn thành hướng dẫn là hành vi không thể gán trực tiếp cho từng người. Thử nghiệm tiếp theo gán phiên bản được cung cấp, rồi phân tích theo nhóm gán ban đầu để đánh giá quyết định đội có thể triển khai.

**Nhánh ngoại lệ:** nếu một cohort tiếp theo thiếu trường kinh nghiệm, không tự gán người thiếu vào nhóm “chưa có kinh nghiệm” và không áp trọng số 50/50 một cách âm thầm. Báo tỷ lệ thiếu theo nhóm hành vi, trình bày nhóm “chưa xác định” riêng trong mô tả và ghi rõ chưa thể tái lập phép chuẩn hóa hai tầng cho toàn cohort. Nếu một tầng không có người ở một trong hai nhóm, không ngoại suy tỷ lệ của ô trống; giới hạn kết luận ở phần dữ liệu có thể so sánh hoặc thiết kế thu thập/thử nghiệm bổ sung.

Các điều kiện nghiệm thu của bản ghi:

- **Given** cohort có đủ D7 và đủ trường kinh nghiệm, **When** tổng hợp bốn ô phân tầng, **Then** tổng số và số quay lại phải khớp bảng gộp 1.000 và 500.
- **Given** cùng trọng số 50/50, **When** chuẩn hóa hai nhóm hành vi, **Then** báo 55%, 45% và +10 điểm phần trăm dưới nhãn “mối liên hệ đã điều chỉnh”, không ghi “tác động đã chứng minh”.
- **Given** dữ liệu thiếu kinh nghiệm hoặc ô phân tầng trống, **When** chuẩn bị quyết định, **Then** bản ghi nêu giới hạn và không đưa ra ước lượng nhân quả thay thế từ giả định không công khai.
- **Given** chỉ có dữ liệu quan sát, **When** họp ưu tiên lộ trình, **Then** đầu ra là quyết định kiểm chứng có kiểm soát, không phải quyết định bỏ/mở rộng dựa riêng vào chênh lệch quan sát.

## 6. Những lời giải thích khác ngoài “A gây ra Y”

### 6.1. Nhân quả ngược

Ví dụ, người dùng có ý định ở lại lâu dài chủ động nhập nhiều dữ liệu và tùy chỉnh không gian làm việc. Nếu quan sát số lần tùy chỉnh đi cùng khả năng gia hạn, có thể sự gắn bó ban đầu thúc đẩy tùy chỉnh, không chỉ tùy chỉnh thúc đẩy gắn bó.

Việc A xuất hiện trước Y trong bản ghi là điều quan trọng nhưng chưa đủ. Ý định, nhu cầu hoặc một trạng thái chưa đo có thể đã tồn tại trước cả hai sự kiện.

### 6.2. Xu hướng chung và mùa vụ

Lượt truy cập và số đơn hàng có thể cùng tăng trong kỳ mua sắm. Số lần dùng tính năng và doanh thu có thể cùng tăng vì tổng người dùng tăng.

Cần kiểm tra:

- Số tuyệt đối hay tỷ lệ trên cùng một đơn vị quan sát?
- Cùng thời điểm có chiến dịch, thay đổi giá hoặc thay đổi cơ cấu người dùng không?
- Mẫu biến động có lặp lại theo ngày trong tuần hoặc mùa không?
- Dữ liệu các ngày liên tiếp có phụ thuộc nhau không?

Không nên coi từng ngày trong chuỗi thời gian là một lần quan sát độc lập nếu hành vi có tính liên tiếp hoặc chu kỳ.

### 6.3. Thiên lệch chọn mẫu và người sống sót

Phân tích chỉ những người còn hoạt động sau 30 ngày đã loại bỏ người rời sớm. Trong mẫu này, một tính năng khó dùng vẫn có thể trông tích cực vì chỉ người kiên trì nhất còn ở lại để sử dụng.

Tương tự, lấy “từng sử dụng tính năng trong tháng” làm nhóm tiếp xúc có thể ưu tiên người tồn tại đủ lâu để có cơ hội dùng tính năng. Nếu kết quả giữ chân cũng được tính trong chính tháng đó, thứ tự thời gian và cơ hội tiếp xúc bị trộn lẫn.

Cách làm tốt hơn là xác định mốc bắt đầu chung, cửa sổ tiếp xúc rõ ràng, cửa sổ kết quả phù hợp và tiêu chí đủ điều kiện không phụ thuộc vào kết quả tương lai.

### 6.4. Sai số đo lường hoặc thay đổi cách ghi nhận

Một bản phát hành có thể vừa thay giao diện vừa làm sự kiện được gửi hai lần. Dashboard tăng không nhất thiết nghĩa là hành vi thật tăng. Một nhóm thiết bị mất sự kiện D7 cũng có thể tạo ra khác biệt giả giữa các nhóm.

Trước khi giải thích về tâm lý hay giá trị sản phẩm, kiểm tra định nghĩa sự kiện, định danh người dùng, trùng lặp, múi giờ và mức đầy đủ của dữ liệu.

## 7. Không phải biến nào cũng nên đưa vào mô hình điều chỉnh

“Kiểm soát càng nhiều biến càng tốt” là một nguyên tắc sai. Vai trò nhân quả của biến quan trọng hơn số lượng biến.

### 7.1. Biến trung gian

Ví dụ giả thuyết:

```text
Hướng dẫn mới ──► Hoàn thành công việc đầu tiên ──► Quay lại D7
```

Hoàn thành công việc đầu tiên có thể là **biến trung gian**, tức một phần cơ chế truyền tác động. Nếu câu hỏi là tổng tác động của hướng dẫn mới lên D7, điều chỉnh máy móc theo biến này có thể chặn mất phần tác động muốn đo.

Bạn vẫn có thể xem biến trung gian để hiểu cơ chế, nhưng việc ước lượng tác động trực tiếp và gián tiếp là một bài toán riêng, cần giả định và thiết kế phù hợp.

### 7.2. Biến hội tụ, hay collider

Xét giả thuyết:

```text
Hướng dẫn mới ──► Hoạt động trong tuần đầu ◄── Động lực ban đầu ──► Quay lại D7
```

Hoạt động trong tuần đầu chịu ảnh hưởng của cả can thiệp lẫn động lực. Nếu chỉ giữ lại những người hoạt động trong tuần đầu, bạn đang chọn mẫu theo một **biến hội tụ**. Việc này có thể tạo ra mối liên hệ giả giữa can thiệp và động lực trong mẫu đã chọn, làm sai lệch so sánh D7.

Ví dụ trực giác: trong nhóm đã hoạt động, người không nhận hỗ trợ có thể cần động lực ban đầu cao hơn mới vượt qua được khó khăn. So sánh họ với người được hỗ trợ không còn giữ được tính tương đương như lúc phân nhóm.

### 7.3. Quy tắc thực hành

Trước khi thêm một biến vào phân tích, hãy hỏi:

1. Biến này có thể bị can thiệp tác động không?
2. Nó là nguyên nhân chung, một phần cơ chế, hay kết quả chung của nhiều nguyên nhân?
3. Việc chỉ lấy một giá trị của biến này có làm loại người dùng khác nhau giữa hai nhóm không?
4. Mình đang muốn đo tổng tác động hay một tác động riêng biệt khác?

Vẽ sơ đồ quan hệ giả thuyết trước khi chọn biến giúp làm rõ những câu hỏi này. Sơ đồ là cách công khai giả định, không phải bằng chứng rằng các mũi tên đều đúng.

## 8. Từ tín hiệu hành vi đến thiết kế kiểm chứng

### 8.1. Bước 1: chuyển tương quan thành giả thuyết có thể hành động

Không nên dừng ở:

> Người hoàn thành hướng dẫn quay lại khác người không hoàn thành.

Hãy chuyển thành:

> Với tài khoản mới chưa từng dùng ứng dụng quản lý công việc, cung cấp hướng dẫn ba bước gắn với một công việc thật sẽ tăng quay lại D7 so với hướng dẫn hiện tại, mà không làm tăng tỷ lệ bỏ dở phiên đầu.

Giả thuyết đã có đối tượng, can thiệp, đối chứng, kết quả và một chỉ số bảo vệ. “Người chưa có kinh nghiệm” phải được xác định trước phân nhóm, không chọn lại sau khi thấy kết quả.

### 8.2. Bước 2: ưu tiên thử nghiệm ngẫu nhiên khi khả thi

Thiết kế tối thiểu gồm:

- **Đơn vị phân nhóm:** ví dụ tài khoản mới. Nếu người dùng trong cùng một nhóm làm việc ảnh hưởng lẫn nhau, cần cân nhắc phân nhóm theo nhóm làm việc.
- **Phân nhóm trước tiếp xúc:** gán phiên bản khi người dùng đủ điều kiện, trước khi trải nghiệm hướng dẫn.
- **Đối chứng rõ ràng:** giữ phiên bản hiện tại, chỉ thay phần muốn kiểm chứng.
- **Chỉ số chính:** quay lại D7 theo một định nghĩa cố định.
- **Chỉ số bảo vệ:** bỏ dở phiên đầu, lỗi, thời gian chờ hoặc phản hồi khó chịu, tùy rủi ro của thay đổi.
- **Thời gian và cỡ mẫu:** xác định theo mức tác động tối thiểu có ý nghĩa, biến động dự kiến và chu kỳ sử dụng; đợi đủ cửa sổ D7.
- **Kiểm tra chất lượng:** tỷ lệ phân nhóm có đúng thiết kế, sự kiện có ghi nhận đều, có lỗi làm người dùng đổi nhóm hoặc tiếp xúc cả hai phiên bản không.

Ngẫu nhiên hóa làm các nhóm tương đương **về kỳ vọng**, không bảo đảm mọi đặc điểm trong mẫu hữu hạn giống hệt nhau. Kết luận còn phụ thuộc việc triển khai đúng và dữ liệu đủ tin cậy.

Phân tích chính nên theo **nhóm được gán ban đầu**, thường gọi là intention-to-treat. Không chuyển người không hoàn thành hướng dẫn mới sang nhóm đối chứng, vì làm vậy đưa sự tự lựa chọn trở lại phép so sánh.

### 8.3. Bước 3: đọc cả độ lớn lẫn độ bất định

Ví dụ thử nghiệm giả định, độc lập với bảng 1.000 người ở phần trước:

| Nhóm được gán | Số người đủ cửa sổ D7 | Số quay lại D7 | Tỷ lệ |
|---|---:|---:|---:|
| Hướng dẫn mới | 1.000 | 280 | 28% |
| Hướng dẫn hiện tại | 1.000 | 250 | 25% |

```text
Chênh lệch tuyệt đối = 28% - 25% = +3 điểm phần trăm
Mức tăng tương đối = (28% - 25%) / 25% = 12%
```

Hai con số mô tả cùng một kết quả, nhưng “tăng 12%” không có nghĩa tăng 12 điểm phần trăm.

Với giả định hai nhóm gồm các quan sát độc lập và dùng xấp xỉ chuẩn đơn giản cho chênh lệch hai tỷ lệ, khoảng tin cậy 95% xấp xỉ là **từ -0,9 đến +6,9 điểm phần trăm**. Ví dụ này chưa phân biệt rõ được một tác động dương với tác động bằng 0; vẫn có cả khả năng giảm nhẹ lẫn tăng đáng kể phù hợp với dữ liệu.

Không nên tuyên bố “đã chứng minh tăng giữ chân” chỉ vì 28% lớn hơn 25%. Cũng không nên tuyên bố “không có tác động” chỉ vì khoảng tin cậy chứa 0. Cần đối chiếu độ bất định, mức tác động có ý nghĩa kinh doanh, chi phí và chỉ số bảo vệ với quy tắc quyết định đã thống nhất.

Không dừng thử nghiệm tùy hứng khi một lần xem số liệu cho kết quả thuận lợi. Nếu cần theo dõi và quyết định liên tục, phải dùng thiết kế phân tích phù hợp thay vì áp dụng máy móc kết quả của thiết kế cố định.

### 8.4. Khi không thể ngẫu nhiên hóa

Dữ liệu quan sát vẫn có giá trị, nhưng phải trình bày rõ giả định nhận diện tác động.

| Cách tiếp cận | Khi có ích | Giới hạn quan trọng |
|---|---|---|
| Phân tầng, chuẩn hóa, hồi quy, ghép cặp hoặc trọng số | Có biến nền đáng tin cậy để làm các nhóm có thể so sánh hơn | Không tự loại bỏ yếu tố gây nhiễu chưa đo; cần đủ độ chồng lấp giữa các nhóm |
| So sánh trước–sau | Mô tả thay đổi quanh thời điểm ra mắt | Trộn tác động sản phẩm với mùa vụ, xu hướng và thay đổi đồng thời |
| Chênh lệch trong chênh lệch | Có nhóm chịu thay đổi và nhóm so sánh qua thời gian | Cần lập luận đáng tin về xu hướng song song nếu không có can thiệp; bị đe dọa bởi cú sốc khác biệt |
| Hồi quy gián đoạn | Quy tắc triển khai theo một ngưỡng rõ ràng | Cần điều kiện phù hợp quanh ngưỡng; tác động thường mang tính cục bộ, không đại diện toàn bộ người dùng |
| Chuỗi thời gian gián đoạn | Có nhiều mốc trước và sau can thiệp | Phụ thuộc cách mô hình hóa xu hướng, mùa vụ, tự tương quan và việc không có thay đổi đồng thời gây nhiễu |

Tên phương pháp không phải giấy chứng nhận nhân quả. Khi quyết định có chi phí lớn, hãy phối hợp với người có chuyên môn về thiết kế thử nghiệm hoặc suy luận nhân quả, thay vì chỉ thêm biến vào một mô hình rồi diễn giải hệ số như tác động.

## 9. Một quy trình đọc phân tích hành vi cho PM

### Bước 1: chốt quyết định cần hỗ trợ

Bạn đang chọn vấn đề cần khám phá, dự báo người có nguy cơ rời bỏ, hay quyết định mở rộng một can thiệp? Mô hình dự báo tốt không nhất thiết cho biết nên tác động vào biến nào.

Ví dụ, số lần liên hệ hỗ trợ có thể dự báo rời bỏ vì nó phản ánh vấn đề chưa được giải quyết. Giảm số lần liên hệ bằng cách giấu nút hỗ trợ không giải quyết nguyên nhân và có thể làm trải nghiệm tệ hơn.

### Bước 2: viết hợp đồng đo lường ngắn

Ghi rõ:

- Đối tượng đủ điều kiện và đơn vị phân tích.
- Mốc bắt đầu, cửa sổ tiếp xúc và cửa sổ kết quả.
- Định nghĩa sự kiện, mẫu số và cách nối định danh.
- Tiêu chí loại trừ được đặt trước, không dựa vào kết quả thuận lợi.
- Phiên bản sản phẩm hoặc chính sách đang được so sánh.

Nếu đơn vị phân nhóm là nhóm làm việc nhưng kết quả đo ở người dùng, cần xử lý sự phụ thuộc trong nhóm khi ước lượng độ bất định.

### Bước 3: liệt kê lời giải thích cạnh tranh

Tối thiểu hãy xét: tác động thật, nguyên nhân chung, nhân quả ngược, lựa chọn mẫu, thay đổi cơ cấu, mùa vụ và lỗi đo lường. Chọn những cơ chế hợp lý với sản phẩm, không liệt kê hàng chục biến không liên quan.

### Bước 4: chọn bằng chứng đủ cho mức rủi ro

- Tín hiệu quan sát có thể đủ để ưu tiên vài cuộc phỏng vấn hoặc làm bản mẫu rẻ.
- Thay đổi dễ đảo ngược có thể triển khai trong thử nghiệm có kiểm soát.
- Quyết định khó đảo ngược, đắt đỏ hoặc ảnh hưởng rộng cần thiết kế đối chứng và kiểm tra rủi ro chặt hơn.

Không cần chờ bằng chứng hoàn hảo mới học hỏi. Nhưng cần tách việc **đầu tư để học** khỏi việc **mở rộng vì đã tin rằng có tác động**.

### Bước 5: báo cáo kết luận và phần chưa biết

Một bản tóm tắt tốt gồm bốn dòng:

1. **Quan sát hoặc thiết kế:** đã so sánh ai, bằng cách nào.
2. **Kết quả:** số tuyệt đối, tỷ lệ, độ lớn chênh lệch và độ bất định phù hợp.
3. **Diễn giải:** điều dữ liệu hỗ trợ và giả định còn cần.
4. **Quyết định:** làm gì tiếp, chưa làm gì, và bằng chứng nào sẽ đổi quyết định.

## 10. Cách diễn đạt không vượt quá bằng chứng

| Cách nói dễ gây hiểu sai | Cách viết phù hợp hơn |
|---|---|
| “Bật thông báo làm giữ chân tăng 20%.” khi chỉ so sánh người tự bật và không bật | “Nhóm tự bật thông báo có tỷ lệ giữ chân cao hơn; chưa tách được ảnh hưởng của nhu cầu và mức gắn bó ban đầu.” |
| “Sau ra mắt doanh thu tăng, tính năng đã thành công.” | “Doanh thu tăng sau ra mắt; cần kiểm tra chiến dịch, cơ cấu khách hàng và nhóm đối chứng trước khi quy phần tăng cho tính năng.” |
| “Đã kiểm soát nhiều biến nên đây là tác động thật.” | “Ước lượng đã điều chỉnh các biến nền đã đo; kết luận nhân quả vẫn phụ thuộc khả năng còn yếu tố gây nhiễu và các giả định thiết kế.” |
| “Không có ý nghĩa thống kê nên hai phiên bản giống nhau.” | “Dữ liệu hiện tại chưa đủ để phân biệt rõ; chưa chứng minh tương đương. Cần xem khoảng ước lượng và ngưỡng khác biệt có ý nghĩa.” |
| “Người dùng tính năng là người giữ chân tốt, nên ép mọi người dùng nó.” | “Tính năng gắn với nhóm giữ chân tốt; cần kiểm chứng can thiệp khuyến khích sử dụng có tạo thêm giá trị hay chỉ tăng thao tác.” |

Trong tài liệu lộ trình, nên tách **niềm tin về vấn đề** và **niềm tin về giải pháp**. Bạn có thể rất chắc người dùng mới gặp khó khăn khi bắt đầu, nhưng chưa chắc hướng dẫn dài hơn là cách giải quyết tốt nhất.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Thấy 34% thấp hơn 66% rồi đề nghị bỏ hướng dẫn | Bỏ qua cơ cấu kinh nghiệm khác nhau; quyết định có thể đi ngược tín hiệu trong từng tầng | Đối chiếu bảng gộp với bảng phân tầng, kiểm tra tổng/mẫu số; viết “chênh lệch quan sát -32 điểm phần trăm”, không viết “hướng dẫn gây giảm 32 điểm” |
| Chuẩn hóa ra +10 điểm phần trăm rồi gọi là tác động đã chứng minh | Mới điều chỉnh một biến đã đo; động lực hay nhu cầu chưa đo vẫn có thể gây nhiễu | Ghi rõ biến và trọng số đã điều chỉnh; đổi “chắc chắn làm tăng” thành “mối liên hệ sau điều chỉnh”, rồi đề xuất kiểm chứng can thiệp |
| Thêm mọi biến, kể cả công việc đầu tiên hoặc hoạt động tuần đầu, vào mô hình | Có thể chặn trung gian hoặc chọn theo hội tụ, làm lệch đại lượng muốn đo | Vẽ quan hệ giả thuyết trước; với tổng tác động, không tự động điều chỉnh biến bị can thiệp tác động; tách phân tích cơ chế thành câu hỏi riêng |
| Chỉ giữ người hoàn thành ở nhánh hướng dẫn mới | Hoàn thành xảy ra sau gán; nhóm còn lại được tự chọn theo động lực/khó khăn nên mất tính so sánh | Sai: so người hoàn thành mới với toàn bộ đối chứng. Đúng: phân tích chính theo nhóm được gán ban đầu, dùng hoàn thành như phân tích bổ sung có giới hạn |
| So doanh thu trước–sau ra mắt rồi quy hết tăng trưởng cho tính năng | Mùa vụ, chiến dịch hoặc cơ cấu thu hút thay đổi cùng lúc; không có phản thực đáng tin | Kiểm tra thay đổi đồng thời, ưu tiên đối chứng ngẫu nhiên khi khả thi; nếu dùng thiết kế quan sát thì công khai giả định và giới hạn |
| Khoảng tin cậy chứa 0 nên tuyên bố “hai phiên bản giống nhau” | Thiếu chính xác bị nhầm với tương đương; có thể bỏ qua lợi ích hoặc tác hại còn phù hợp dữ liệu | Báo cả ước lượng điểm và khoảng; đối chiếu ngưỡng ý nghĩa thực tế, chỉ kết luận tương đương khi có thiết kế và tiêu chuẩn tương đương thích hợp |
| Đưa tài khoản mới 5 ngày tuổi vào mẫu số D7 hoặc đếm sự kiện gửi trùng | Cửa sổ chưa trưởng thành/lỗi đo làm tỷ lệ giảm hoặc tăng giả; giải thích nhân quả từ dữ liệu sai không đáng tin | Chốt tuổi cohort, đợi đủ cửa sổ, kiểm tra trùng lặp và định danh; nếu đo lường lỗi thì sửa, tính lại và hoãn quyết định thay vì sửa câu chuyện |

## Bài thực hành

Bốn bài dưới đây có đầu vào riêng và tăng dần từ tính toán đến xử lý sai lệch, rồi thiết kế kiểm chứng. Không cộng mẫu giữa các bài hoặc với ví dụ thử nghiệm ở phần 8.

### Bài 1. Đọc đúng chênh lệch quan sát

**Đầu vào:** cohort giả định đã đủ D7 có 500 người hoàn thành hướng dẫn, trong đó 170 người quay lại; 500 người không hoàn thành, trong đó 330 người quay lại. Hoàn thành được người dùng tự chọn trong 24 giờ đầu.

**Đầu ra yêu cầu:** tính hai tỷ lệ, chênh lệch “hoàn thành trừ không hoàn thành” theo điểm phần trăm; viết một câu mô tả và một câu nêu giới hạn của kết luận “hãy bỏ hướng dẫn”.

### Bài 2. Chuẩn hóa và kiểm tra lời giải thích cạnh tranh

**Đầu vào:** dữ liệu giả định độc lập để giải bài, mỗi ô ghi số quay lại D7/tổng số:

| Kinh nghiệm trước đăng ký | Hoàn thành | Không hoàn thành |
|---|---:|---:|
| Chưa có kinh nghiệm | 80/400 | 10/100 |
| Đã có kinh nghiệm | 90/100 | 320/400 |

Cơ cấu mục tiêu được ấn định là 50% mỗi nhóm kinh nghiệm. Đồng nghiệp kết luận: “Chuẩn hóa được +10 điểm phần trăm, hướng dẫn chắc chắn có tác dụng.”

**Đầu ra yêu cầu:** tính tỷ lệ trong bốn ô, chênh lệch trong mỗi tầng và hai tỷ lệ chuẩn hóa; giải thích đảo chiều so với bảng gộp. Chỉ ra phần đúng/sai trong phát biểu của đồng nghiệp và nêu hai nguyên nhân chung chưa đo có thể ảnh hưởng cả hoàn thành lẫn D7, kèm cơ chế.

### Bài 3. Ngoại lệ: người không hoàn thành trong thử nghiệm

**Đầu vào:** thử nghiệm giả định gán ngẫu nhiên 1.000 tài khoản cho hướng dẫn mới và 1.000 cho hướng dẫn hiện tại; tất cả đủ cửa sổ D7, phân nhóm và ghi nhận đã được xác minh. Trong nhóm mới, 400 người hoàn thành có 160 người quay lại; 600 người không hoàn thành có 120 người quay lại. Nhóm hiện tại có 250 người quay lại trên toàn bộ 1.000 người. Đồng nghiệp muốn so 160/400 với 250/1.000. Khoảng tin cậy 95% của chênh lệch theo nhóm gán được cung cấp là xấp xỉ -0,9 đến +6,9 điểm phần trăm, với giả định quan sát độc lập và xấp xỉ chuẩn.

**Đầu ra yêu cầu:** chỉ ra lỗi chọn mẫu; tính lại hai tỷ lệ và chênh lệch phân tích chính theo nhóm gán; viết hai câu diễn giải khoảng ước lượng, phân biệt “chưa đủ bằng chứng tác động dương” với “đã chứng minh không tác động”.

### Bài 4. Thiết kế kiểm chứng cho quyết định lộ trình

**Đầu vào:** một ứng dụng quản lý công việc muốn hỗ trợ tài khoản cá nhân mới chưa từng dùng công cụ cùng loại. Sản phẩm có hướng dẫn hiện tại; nhóm đề xuất hướng dẫn ba bước gắn với một công việc thật. D7 là tạo hoặc hoàn thành công việc trong giờ [168, 192) từ đăng ký. Rủi ro cần theo dõi là người dùng bỏ dở phiên đầu. Chưa có dữ liệu thử nghiệm; không giả định hiệu quả đã biết.

**Đầu ra yêu cầu:** viết bản đề xuất 6–8 dòng, nêu giả thuyết, can thiệp/đối chứng, tiêu chí đủ điều kiện trước gán, đơn vị và thời điểm gán, phân tích chính, chỉ số chính/bảo vệ, thông tin cần khóa về cỡ mẫu và ngưỡng quyết định trước khi chạy. Kết bằng quyết định hiện tại và bằng chứng có thể làm đổi quyết định. Nêu cách xử lý nếu triển khai sau này chuyển sang tài khoản nhóm có người dùng ảnh hưởng lẫn nhau.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Hai tỷ lệ là 170/500 = 34% và 330/500 = 66%; chênh lệch là -32 điểm phần trăm. “Trong cohort này, nhóm hoàn thành có tỷ lệ D7 thấp hơn 32 điểm phần trăm. Chưa có cơ sở bỏ hướng dẫn vì hai nhóm tự chọn có thể khác nhu cầu, kinh nghiệm hoặc động lực ban đầu.” Cách viết này mô tả đúng dữ liệu mà không quy khác biệt cho can thiệp chưa được kiểm chứng.

**Bài 2.** Bốn tỷ lệ lần lượt là 20%, 10%, 90%, 80%; chênh lệch trong cả hai tầng đều +10 điểm phần trăm. Chuẩn hóa cho nhóm hoàn thành là 0,5 × 20% + 0,5 × 90% = 55%; cho nhóm không hoàn thành là 0,5 × 10% + 0,5 × 80% = 45%. Bảng gộp là 170/500 = 34% so với 330/500 = 66% vì nhóm hoàn thành có 80% người chưa kinh nghiệm, còn nhóm không hoàn thành có 80% người đã có kinh nghiệm. Đồng nghiệp đúng về chênh lệch chuẩn hóa nhưng sai khi coi đó là bằng chứng chắc chắn: mới cân bằng trọng số của một biến đã đo, chưa loại mọi nguyên nhân chung. Ví dụ, nhu cầu quản lý công việc cấp thiết có thể thúc đẩy cả việc học hướng dẫn và quay lại; thời gian rảnh ban đầu có thể giúp người dùng hoàn thành hướng dẫn và duy trì sử dụng. Hai cơ chế là giả thuyết cần kiểm tra, không phải dữ kiện trong bảng.

**Bài 3.** So 160/400 = 40% với 25% đã loại 600 người không hoàn thành khỏi riêng nhóm mới. Hoàn thành là hành vi sau gán, chịu ảnh hưởng của trải nghiệm và động lực, nên phép lọc làm mất tính so sánh của nhóm gán. Phân tích chính giữ đủ 1.000 người ở mỗi nhánh: nhóm mới (160 + 120)/1.000 = 28%; nhóm hiện tại 250/1.000 = 25%; chênh lệch +3 điểm phần trăm. “Ước lượng điểm nghiêng về lợi ích nhưng khoảng từ -0,9 đến +6,9 điểm phần trăm còn chứa 0 nên chưa đủ bằng chứng rõ về tác động dương. Khoảng này cũng chứa lợi ích đáng kể, vì vậy chưa chứng minh không tác động hoặc hai phiên bản tương đương.” Đọc cả khoảng giúp tránh chọn kết luận chỉ từ dấu của ước lượng điểm.

**Bài 4.** Một phương án đề xuất gồm tám dòng:

1. Giả thuyết: cung cấp hướng dẫn ba bước gắn với công việc thật làm tăng D7 cho tài khoản mới chưa có kinh nghiệm mà không tăng bỏ dở quá ngưỡng chấp nhận.
2. Điều kiện đủ được chốt từ lúc đăng ký, trước tiếp xúc; không lọc theo hoàn thành hoặc hoạt động sau gán.
3. Gán ngẫu nhiên theo tài khoản cá nhân ngay trước lần đầu hiển thị hướng dẫn, giữ gán ổn định.
4. Nhánh can thiệp nhận hướng dẫn mới; đối chứng nhận hướng dẫn hiện tại, giữ các thay đổi khác như nhau.
5. Chỉ số chính là D7 trong giờ [168, 192); chỉ số bảo vệ là tỷ lệ bỏ dở phiên đầu theo định nghĩa sự kiện thống nhất trước khi chạy.
6. Phân tích chính theo nhóm gán ban đầu; khóa mức tác động tối thiểu có ý nghĩa, sai số chấp nhận, cỡ mẫu, thời hạn, ngưỡng bảo vệ và quy tắc đọc kết quả trước khi chạy, đợi mọi cohort đủ D7.
7. Hiện tại ưu tiên thử nghiệm, chưa mở rộng; chỉ đổi quyết định sau khi dữ liệu đáng tin, độ lớn/độ bất định đáp ứng ngưỡng giá trị và chỉ số bảo vệ đạt yêu cầu, vì chưa có bằng chứng hiệu quả.
8. Nếu chuyển sang nhóm làm việc có ảnh hưởng lẫn nhau, cân nhắc gán theo nhóm và tính cỡ mẫu/độ bất định theo cấu trúc cụm để tránh coi thành viên cùng nhóm là quan sát độc lập.

Không có một cỡ mẫu đúng duy nhất từ đầu vào này: cần tỷ lệ nền, ngưỡng tác động và thiết kế phân tích. Ghi rõ phần cần khóa trước chạy chính xác hơn việc tự đặt con số.

</details>

## Câu hỏi tự kiểm tra

1. Hệ số Pearson gần 0 có loại trừ mọi quan hệ giữa hai biến không? Vì sao?
2. Một biến được ghi nhận trước can thiệp và tương quan với kết quả đã chắc chắn là yếu tố gây nhiễu chưa?
3. A xảy ra trước Y trong nhật ký sự kiện có đủ chứng minh A gây ra Y không?
4. Biến trung gian và biến hội tụ khác nhau thế nào? Vì sao điều chỉnh cả hai theo thói quen có thể làm sai câu hỏi nhân quả?
5. Vì sao tác động của việc cung cấp hướng dẫn mới khác với chênh lệch giữa người tự hoàn thành và không hoàn thành?
6. Tăng từ 25% lên 28% là tăng bao nhiêu điểm phần trăm và bao nhiêu phần trăm tương đối? Vì sao cần ghi rõ cả mẫu số và loại chênh lệch?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Pearson đo liên hệ tuyến tính; quan hệ chữ U có thể cho hệ số gần 0 dù hai biến có liên hệ rõ, nên cần xem đồ thị và bối cảnh chứ không chỉ một hệ số.
2. Chưa. Cần lập luận rằng biến là nguyên nhân chung của tiếp xúc/hành vi và kết quả; thứ tự thời gian và tương quan chỉ là thông tin hỗ trợ, không tự xác lập vai trò nhân quả.
3. Không. Nhu cầu hoặc ý định có trước cả hai có thể gây ra A rồi Y; lỗi ghi nhận và chọn mẫu cũng chưa được loại bỏ. Thứ tự thời gian cần thiết cho diễn giải phù hợp nhưng không thay được đối chứng và giả định nhận diện.
4. Trung gian nằm trên đường truyền tác động, còn hội tụ là kết quả chung của hai nguyên nhân. Điều chỉnh trung gian có thể chặn một phần tổng tác động; chọn mẫu/điều chỉnh theo hội tụ có thể mở đường liên hệ giả giữa các nguyên nhân, nên phải xác định vai trò và đại lượng muốn đo trước.
5. Cung cấp phiên bản là can thiệp đội có thể gán; hoàn thành là hành vi do người dùng tự chọn và có thể chịu tác động của động lực, kinh nghiệm lẫn phiên bản. Vì vậy so nhóm tự hoàn thành không ước lượng trực tiếp hiệu quả của việc triển khai phiên bản mới.
6. Tăng 3 điểm phần trăm; mức tăng tương đối là (28% - 25%)/25% = 12%. Dùng mẫu số 25% cho tỷ lệ tương đối và báo số người/mẫu số quan sát giúp người đọc không nhầm 12% tương đối với tăng 12 điểm phần trăm hoặc đánh giá sai độ chắc chắn từ mẫu nhỏ.

</details>

## Checklist nghiệm thu

- [ ] Câu hỏi nhân quả nêu đối tượng, can thiệp, đối chứng, chỉ số và cửa sổ kết quả cụ thể.
- [ ] Định nghĩa hành vi, đơn vị phân tích, mốc đăng ký và cửa sổ [168, 192) được giữ nhất quán khi đo D7.
- [ ] Tất cả cohort đã đủ thời gian D7; không gán nhãn không quay lại cho tài khoản chưa đến cửa sổ đo.
- [ ] Bảng tỷ lệ có số quay lại và mẫu số; tổng của bảng phân tầng khớp bảng gộp.
- [ ] Có sơ đồ giả thuyết, phân biệt ít nhất nguyên nhân chung với trung gian/hội tụ trước khi chọn biến điều chỉnh.
- [ ] Khi chuẩn hóa, dùng cùng cơ cấu mục tiêu cho hai nhóm và ghi rõ đó là cơ cấu nào, không gọi chênh lệch điều chỉnh là nhân quả khi chưa đủ giả định.
- [ ] Trường kinh nghiệm thiếu và ô không có người được báo riêng; không âm thầm điền hoặc ngoại suy để tạo kết quả thuận lợi.
- [ ] Thử nghiệm gán trước tiếp xúc, kiểm tra chất lượng gán và phân tích chính theo nhóm gán; không loại người chỉ vì không hoàn thành hướng dẫn.
- [ ] Kết quả phân biệt điểm phần trăm với phần trăm tương đối, báo độ bất định phù hợp và không đồng nhất “chưa rõ” với “không tác động”.
- [ ] Quyết định ghi rõ chỉ số bảo vệ, phần chưa biết và bằng chứng cần để đổi hướng; dữ liệu hành vi được dùng trong phạm vi cần thiết, không đưa định danh cá nhân vào bản ghi tổng hợp.

## 11. Ghi nhớ để ra quyết định

- **Tương quan:** hai biến đi cùng nhau trong dữ liệu.
- **Nhân quả:** một can thiệp tạo ra khác biệt so với tình huống đối chứng phù hợp.
- **Gây nhiễu:** nguyên nhân chung làm mối liên hệ quan sát được không phản ánh riêng tác động cần biết.
- Phân tầng có thể đảo chiều kết luận; điều chỉnh theo biến sai cũng có thể tạo thêm thiên lệch.
- Hành vi tự chọn không tương đương việc được gán một trải nghiệm sản phẩm.
- Đối với PM, câu hỏi cuối cùng không phải “biến nào đi cùng chỉ số tốt?”, mà là **“thay đổi nào chúng ta có thể thực hiện sẽ tạo thêm giá trị cho đúng người dùng, với rủi ro chấp nhận được?”**

## Tài liệu tham khảo

1. [Hernán & Robins — Causal Inference: What If, trang sách chính thức của tác giả](https://miguelhernan.org/whatifbook)
   - Tra cứu phản thực, tác động nhân quả, gây nhiễu, chọn mẫu và sơ đồ nhân quả; tải bản sách cập nhật từ trang này để xem các giả định đằng sau điều chỉnh dữ liệu quan sát.
2. [NIST/SEMATECH e-Handbook — Experiments and Experimental Design](https://www.itl.nist.gov/div898/handbook/ppc/section1/ppc136.htm)
   - Tra cứu phân biệt tương quan với nhân quả và vai trò của thiết kế thí nghiệm khi chuyển từ quan sát sang cải thiện kết quả.
3. [Microsoft Research — Online Experimentation at Microsoft](https://www.microsoft.com/en-us/research/publication/online-experimentation-at-microsoft/)
   - Tra cứu công trình gốc về kiểm chứng ảnh hưởng của thay đổi sản phẩm bằng thử nghiệm có đối chứng và ngẫu nhiên hóa, thay vì chỉ dựa vào ưu tiên tính năng theo trực giác.
