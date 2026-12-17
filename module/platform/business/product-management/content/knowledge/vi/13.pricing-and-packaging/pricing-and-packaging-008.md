# Phân tích ảnh hưởng của giá đến chuyển đổi, giữ chân và unit economics

> **Trọng tâm bài học:** Nối tác động của giá lên chuyển đổi, giữ chân và đóng góp tích lũy để đánh giá cả chính sách giá, thay vì tối ưu một tỷ lệ riêng lẻ. **Nguyên tắc cốt lõi:** So sánh trên cùng tập đủ điều kiện, cùng tuổi cohort và cùng phạm vi chi phí; chỉ quyết định sau khi xem cả sự bất định lẫn chỉ số bảo vệ trải nghiệm.

## Mục tiêu học tập

- Xây dựng chuỗi tác động từ giá đến chuyển đổi, hành vi sử dụng, giữ chân và lợi nhuận đóng góp.
- Chọn đúng mẫu số, cohort và thời gian quan sát cho các chỉ số.
- Tính mức chuyển đổi hòa vốn khi giá thay đổi, không đánh đồng doanh thu với lợi nhuận.
- Thiết kế thử nghiệm và diễn giải kết quả mà không nhầm tương quan với quan hệ nhân quả.
- Đưa ra quyết định giá có điều kiện, dựa trên số liệu, sự bất định và trải nghiệm khách hàng.

Một mức giá cao hơn có thể làm ít người mua hơn nhưng tạo ra nhiều lợi nhuận đóng góp hơn. Nó cũng có thể cải thiện doanh thu tháng đầu rồi làm khách hàng rời đi sớm hơn, khiến kết quả sau ba tháng kém đi. Vì vậy, đánh giá giá không thể dừng ở câu hỏi “tỷ lệ chuyển đổi tăng hay giảm?”.

Trong quản lý sản phẩm, phân tích giá là kiểm chứng một giả thuyết về giá trị: **nhóm khách hàng nào sẵn sàng trả bao nhiêu, duy trì việc trả tiền trong bao lâu, và doanh nghiệp còn lại bao nhiêu sau chi phí phục vụ họ?** Kết quả giúp quyết định giữ giá, thay đổi gói, thử nghiệm tiếp hay điều chỉnh phân khúc mục tiêu.

## 1. Nhìn giá như một hệ thống tác động

### 1.1. Ba lớp kết quả cần đọc cùng nhau

| Lớp kết quả | Câu hỏi chính | Ví dụ chỉ số |
|---|---|---|
| Chuyển đổi | Bao nhiêu người đủ điều kiện trở thành người trả tiền? | Tỷ lệ mua lần đầu, dùng thử sang trả phí, hoàn tất thanh toán |
| Giữ chân | Người đã mua có tiếp tục nhận được giá trị và trả tiền không? | Giữ chân khách hàng, gia hạn, hạ gói, giữ chân doanh thu |
| Unit economics | Sau chi phí, một khách hàng hoặc một cơ hội tiếp cận tạo ra bao nhiêu giá trị kinh tế? | Biên đóng góp, CAC, đóng góp theo cohort, thời gian hoàn vốn |

Giá tác động vào cả ba lớp, không nhất thiết cùng chiều. Một sơ đồ đơn giản:

```mermaid
flowchart TD
    A["Giá và cấu trúc gói"] --> B["Cảm nhận giá trị và khả năng chi trả"]
    B --> C["Quyết định mua và chuyển đổi"]
    A --> D["Kỳ vọng sau mua"]
    D --> E["Mức sử dụng và yêu cầu hỗ trợ"]
    E --> F["Gia hạn, hạ gói hoặc rời bỏ"]
    A --> G["Doanh thu trên khách và phí thanh toán"]
    E --> H["Chi phí phục vụ trực tiếp"]
    C --> I["Đóng góp tích lũy trên tài khoản đủ điều kiện"]
    F --> I
    G --> I
    H --> I
    J["Chi phí thu hút phân bổ"] --> I
    I --> K["Giữ giá, đổi gói hoặc kiểm chứng tiếp"]
```

Đây là bản đồ giả thuyết, không phải bằng chứng rằng mọi mũi tên đều đã được xác nhận. PM cần dùng dữ liệu hành vi, nghiên cứu người dùng và thử nghiệm để kiểm chứng từng mắt xích quan trọng.

### 1.2. Giá thay đổi có thể đồng thời thay đổi tập khách mua

Ví dụ, tăng giá một công cụ quản lý công việc có thể khiến người dùng cá nhân ít mua hơn, trong khi nhóm doanh nghiệp vẫn chấp nhận. Doanh thu bình quân tăng và tỷ lệ giữ chân của người mua cũng có thể tăng vì tập khách mới có nhu cầu mạnh hơn.

Không nên kết luận ngay rằng “giá cao làm khách hàng trung thành hơn”. Khách mua sau tăng giá có thể là một nhóm khác. Ngược lại, tỷ lệ giữ chân giảm có thể đến từ kỳ vọng cao hơn, onboarding chưa đáp ứng, hoặc thay đổi cơ cấu kênh thu hút.

**Cần phân biệt hai câu hỏi:**

1. Chính sách giá mới tạo ra kết quả gì trên toàn bộ tập khách hàng mục tiêu?
2. Vì sao những người đã mua ở mỗi mức giá có hành vi khác nhau?

Câu hỏi thứ nhất phù hợp với chỉ số trên toàn bộ người được phân bổ thử nghiệm. Câu hỏi thứ hai cần phân tích sâu và thường chưa có câu trả lời nhân quả chỉ từ việc so sánh người mua.

### 1.3. Tách giá khỏi đóng gói khi cần học về riêng giá

Nếu cùng lúc tăng giá, thêm tính năng, đổi hạn mức và đổi từ thanh toán tháng sang năm, kết quả phản ánh cả gói thay đổi. Không thể quy toàn bộ kết quả cho giá niêm yết.

Có hai lựa chọn hợp lý:

- **Muốn ước lượng tác động riêng của giá:** giữ nguyên tính năng, hạn mức, chu kỳ thanh toán và trải nghiệm chính.
- **Muốn đánh giá một đề xuất giá trị mới:** thử cả cấu trúc gói, nhưng gọi đúng đây là tác động của chính sách giá và đóng gói mới.

Cả hai đều có ích. Sai lầm là thử lựa chọn thứ hai nhưng báo cáo như lựa chọn thứ nhất.

## 2. Chuẩn hóa dữ liệu trước khi tính chỉ số

### 2.1. Xác định đơn vị phân tích

Đơn vị phù hợp phụ thuộc cách sản phẩm được mua:

- B2C: thường là tài khoản khách hàng, không phải số phiên truy cập.
- B2B: thường là tổ chức hoặc tài khoản thanh toán; số ghế là một biến trong hợp đồng.
- Tính phí theo mức sử dụng: cần theo dõi cả khách hàng và đơn vị tiêu thụ, chẳng hạn lượt xử lý hoặc dung lượng.
- Marketplace: cần tách người mua, người bán, giao dịch và phần doanh thu nền tảng thực sự nhận được.

Không dùng doanh số giao dịch toàn sàn làm doanh thu của nền tảng nếu nền tảng chỉ hưởng một phần phí. Không chia chi phí phục vụ một tổ chức cho số phiên truy cập rồi gọi đó là kinh tế trên khách hàng.

### 2.2. Chốt một “hợp đồng đo lường” ngắn

Trước khi xem kết quả, ghi rõ:

| Thành phần | Ví dụ quy ước |
|---|---|
| Tập đủ điều kiện | Tài khoản mới thuộc phân khúc mục tiêu, chưa từng trả phí |
| Đơn vị phân bổ | Một tài khoản nhận một nhánh giá ổn định |
| Mẫu số chuyển đổi | Toàn bộ tài khoản đủ điều kiện được phân bổ, kể cả không mua |
| Cửa sổ chuyển đổi | Thanh toán lần đầu trong 7 ngày sau phân bổ |
| Tuổi cohort | Tháng thứ nhất, thứ hai, thứ ba tính từ lần trả phí đầu tiên |
| Định nghĩa giữ chân | Còn thuê bao trả phí hợp lệ tại mốc quan sát đã định |
| Tiền tệ và chu kỳ | VNĐ, theo tháng; không trộn giá tháng với hợp đồng năm |
| Doanh thu thuần dùng trong mô hình | Sau giảm giá, hoàn tiền; không gồm khoản thuế thu hộ |
| Phạm vi chi phí | Liệt kê khoản nào thuộc phục vụ, khoản nào thuộc thu hút |

Tùy mô hình kinh doanh, bạn có thể cần một cách ghi nhận doanh thu khác. Điều quan trọng là không trộn tiền thu về, doanh thu ghi nhận và giá trị hợp đồng trong cùng phép so sánh.

Ví dụ, thu trước 2,4 triệu đồng cho một năm không tự động tương đương 2,4 triệu đồng doanh thu của tháng đầu. Nó cải thiện dòng tiền, nhưng nghĩa vụ cung cấp dịch vụ vẫn kéo dài. Khi chuẩn hóa MRR để so sánh, cần quy đổi phần thuê bao định kỳ theo tháng và loại các khoản không định kỳ.

### 2.3. Thu thập sự kiện đủ để nối hành vi với tiền

Một bộ dữ liệu tối thiểu có thể gồm:

- Mã tài khoản hoặc tổ chức, nhánh thử nghiệm, thời điểm phân bổ.
- Mức giá và phiên bản gói thực sự hiển thị, chu kỳ thanh toán, đơn vị tiền tệ.
- Bắt đầu thanh toán, thanh toán thành công, lỗi thanh toán và lý do lỗi.
- Ngày bắt đầu trả phí, gia hạn, hủy, hạ gói, nâng gói, hoàn tiền.
- Doanh thu thuần, chi phí phục vụ trực tiếp, chi phí thanh toán.
- Sự kiện nhận giá trị cốt lõi, mức sử dụng và yêu cầu hỗ trợ.
- Kênh thu hút và phân khúc nghiệp vụ được xác định trước thử nghiệm.

Ghi nhận phân bổ độc lập với lượt xem trang giá để có thể phân tích toàn bộ tập được phân bổ. Lượt thực sự nhìn thấy giá là dữ liệu kiểm tra việc triển khai và phân tích bổ sung, không phải lý do tùy tiện loại người khỏi mẫu sau khi đã phân bổ.

Không cần thu thập thông tin cá nhân vượt quá mục tiêu đo lường. Những định danh dùng cho phân tích nên được kiểm soát truy cập và có thể dùng dạng giả danh khi phù hợp.

## 3. Đọc chuyển đổi: giảm chưa chắc xấu, tăng chưa chắc tốt

### 3.1. Không trộn các tỷ lệ ở những đoạn phễu khác nhau

Một số tỷ lệ thường gặp:

```text
Chuyển đổi sang trả phí = Số tài khoản trả phí lần đầu
                         / Số tài khoản đủ điều kiện

Dùng thử sang trả phí = Số tài khoản dùng thử chuyển sang trả phí
                       / Số tài khoản bắt đầu dùng thử đủ thời gian quan sát

Hoàn tất thanh toán = Số tài khoản thanh toán thành công
                      / Số tài khoản bắt đầu thanh toán
```

Phải thống nhất cửa sổ quan sát, quy tắc chống đếm trùng và tập khách của mỗi công thức. Không lấy số giao dịch thành công chia cho số người bắt đầu thanh toán nếu một người có thể tạo nhiều giao dịch.

Giá mới có thể khiến ít người bắt đầu thanh toán hơn nhưng tỷ lệ hoàn tất của người đã bắt đầu cao hơn. Chỉ xem đoạn cuối sẽ bỏ sót sự mất mát ở đoạn đầu.

### 3.2. Tách giảm theo điểm phần trăm và giảm tương đối

Nếu chuyển đổi giảm từ 5% xuống 4,2%:

- Giảm tuyệt đối: `4,2% - 5% = -0,8 điểm phần trăm`.
- Giảm tương đối: `(4,2% / 5%) - 1 = -16%`.

Hai cách đều đúng nhưng trả lời câu hỏi khác nhau. Khi báo cáo, nên nêu cả mức đầu và cuối để tránh hiểu nhầm.

### 3.3. Hòa vốn doanh thu khác hòa vốn lợi nhuận đóng góp

Nếu lượng khách đủ điều kiện không đổi, chưa xét giữ chân:

```text
Doanh thu trên một khách đủ điều kiện = c × P
```

Trong đó `c` là xác suất mua, `P` là doanh thu thuần kỳ đầu của một người mua.

Khi đổi từ phương án A sang B, chuyển đổi tối thiểu để giữ nguyên doanh thu kỳ đầu là:

```text
c_B tối thiểu = c_A × P_A / P_B
```

Nhưng nếu chi phí phục vụ hoặc phí thanh toán thay đổi, cần dùng đóng góp trên người mua:

```text
m = Doanh thu thuần - Chi phí phục vụ trực tiếp trong kỳ

Đóng góp kỳ đầu trên một khách đủ điều kiện = c × m

c_B tối thiểu = c_A × m_A / m_B
```

Công thức cuối giả định `m_B > 0` và các điều kiện so sánh khác giữ nguyên. Nếu `m_B <= 0`, tăng số người mua không giải quyết được bài toán đóng góp dương của mỗi người mua trong kỳ đó.

Mức chuyển đổi hòa vốn này chưa tính chi phí thu hút khác nhau, thời gian giữ chân, chi phí triển khai giá mới hoặc chi phí cố định. Nó là bước kiểm tra nhanh, không phải kết luận cuối cùng.

### 3.4. Dùng độ co giãn như tín hiệu, không như hằng số

Độ co giãn mô tả mức thay đổi tương đối của lượng cầu so với mức thay đổi tương đối của giá. Khi lượng khách đủ điều kiện như nhau, chuyển đổi có thể đại diện cho lượng cầu trong phạm vi thử nghiệm. Với thay đổi hữu hạn, có thể dùng công thức trung điểm:

```text
E = [(c_B - c_A) / ((c_A + c_B) / 2)]
    / [(P_B - P_A) / ((P_A + P_B) / 2)]
```

Dấu âm thường biểu thị giá tăng đi cùng lượng mua giảm. Tuy nhiên:

- Độ co giãn có thể khác theo phân khúc, khoảng giá và thời gian.
- Một thử nghiệm ngắn chưa phản ánh phản ứng tại kỳ gia hạn tiếp theo.
- Khi cùng đổi tính năng hoặc kênh thu hút, đây không còn là ước lượng sạch cho riêng giá.
- Tối ưu doanh thu dựa vào độ co giãn chưa đồng nghĩa tối ưu lợi nhuận.

Không ngoại suy một kết quả trong khoảng 200.000–250.000 đồng sang mọi mức giá khác.

## 4. Đọc giữ chân: phải đặt trên cùng tuổi cohort

### 4.1. Ba góc nhìn bổ sung cho nhau

**Giữ chân khách hàng trả phí** trả lời bao nhiêu khách thuộc một cohort còn trả phí ở một mốc tuổi nhất định:

```text
R_t = Số khách thuộc cohort còn trả phí tại mốc t
      / Số khách trả phí ban đầu của cohort
```

Mẫu số giữ nguyên là cohort ban đầu. Không đưa khách mới vào tử số. Cần nói rõ có tính khách quay lại sau khi hủy hay không. Nếu dùng định nghĩa duy trì liên tục, khách đã rời rồi quay lại không được tính như chưa từng rời.

**Giữ chân sử dụng** cho biết khách còn thực hiện hành vi tạo giá trị hay không. Một người trả trước cả năm vẫn có thể đã ngừng sử dụng ở tháng thứ hai. Vì vậy, trả phí chưa đủ để khẳng định sản phẩm còn hữu ích.

**Giữ chân doanh thu** phản ánh nâng gói, hạ gói, tăng hoặc giảm số ghế và rời bỏ. Với MRR của một tập khách có mặt từ đầu kỳ:

```text
GRR = (MRR đầu kỳ - MRR mất do rời bỏ - MRR giảm do thu hẹp)
      / MRR đầu kỳ

NRR = (MRR đầu kỳ + MRR tăng do mở rộng
       - MRR giảm do thu hẹp - MRR mất do rời bỏ)
      / MRR đầu kỳ
```

GRR là giữ chân doanh thu gộp; NRR là giữ chân doanh thu thuần. Cả hai đều không cộng doanh thu từ khách mới trong kỳ. Với quy ước này, GRR không vượt 100%, còn NRR có thể vượt 100%.

NRR tăng sau tăng giá không chứng minh khách nhận được nhiều giá trị hơn. Nó có thể phản ánh đơn thuần mức tiền cao hơn từ số khách còn lại, trong khi số lượng khách và mức sử dụng đi xuống. Khi có thay đổi giá, nên tách phần tăng do giá khỏi phần tăng do mua thêm ghế, thêm tính năng hoặc dùng nhiều hơn.

### 4.2. Không so cohort mới một tháng với cohort cũ sáu tháng

Nếu nhóm giá mới chỉ tồn tại 30 ngày, chưa có dữ liệu giữ chân ngày 90. Không xem người chưa đủ tuổi quan sát là người đã rời bỏ, cũng không xem họ là đã giữ chân thành công đến ngày 90.

Hai cách xử lý:

- So sánh ở mốc mà mọi cohort được đưa vào phân tích đều đã đủ thời gian quan sát.
- Khi cần sử dụng dữ liệu chưa trưởng thành, dùng phương pháp xử lý quan sát bị kiểm duyệt phù hợp, chẳng hạn phân tích sống còn, và nêu rõ giả định.

PM không cần tự triển khai mô hình thống kê phức tạp để nhận ra vấn đề: **mốc thời gian chưa xảy ra thì chưa phải kết quả đã quan sát**.

### 4.3. Tách rời bỏ tự nguyện và lỗi thu tiền

Giá mới có thể làm khách chủ động hủy vì không còn thấy đáng tiền. Nó cũng có thể làm giao dịch thất bại do hạn mức thanh toán hoặc lỗi xử lý một phương thức trả tiền. Hai cơ chế cần hai cách xử lý khác nhau.

Theo dõi riêng:

- Hủy hoặc không gia hạn do lựa chọn của khách.
- Không thu được tiền dù khách chưa chủ động hủy.
- Hạ gói hoặc giảm sử dụng để kiểm soát hóa đơn.
- Hoàn tiền sau mua và lý do liên quan đến kỳ vọng.

Thời điểm bấm hủy và thời điểm hết quyền trả phí không phải lúc nào cũng trùng nhau. Nếu sản phẩm cho dùng đến hết kỳ đã trả, cần giữ cả hai mốc và dùng đúng định nghĩa trong báo cáo.

## 5. Kết nối sang unit economics

Unit economics là kinh tế trên một đơn vị, chẳng hạn một khách hàng, một tổ chức hoặc một giao dịch. Trước khi dùng thuật ngữ này, phải nói rõ đơn vị và chân trời thời gian.

### 5.1. Doanh thu, lãi gộp và lợi nhuận đóng góp không thay thế nhau

Trong bài này, dùng quy ước phân tích:

```text
Doanh thu thuần = Doanh thu theo giá bán
                 - Giảm giá - Hoàn tiền
                 (không gồm khoản thuế thu hộ)

Đóng góp trước chi phí thu hút = Doanh thu thuần
                               - Chi phí phục vụ trực tiếp đã quy định
```

Chi phí phục vụ trực tiếp có thể gồm hạ tầng theo mức dùng, phí dịch vụ bên thứ ba, phí thanh toán và hỗ trợ biến đổi. Phải ghi rõ khoản nào được tính, khoản nào chưa tính. Nếu chi phí hỗ trợ được phân bổ thay vì đo trực tiếp, cần ghi đó là ước tính.

Cách phân loại giá vốn và chi phí bán hàng trong báo cáo kế toán có thể khác quy ước phân tích này. Vì vậy, không tự gọi một số đóng góp là lãi gộp nếu phạm vi chi phí không khớp. Cũng không gọi đó là lợi nhuận ròng của doanh nghiệp: lương đội sản phẩm, nghiên cứu phát triển, văn phòng và các chi phí cố định có thể chưa được trừ.

### 5.2. CAC phải cùng cohort và cùng định nghĩa

```text
CAC = Chi phí thu hút khách hàng của tập được xét
      / Số khách trả phí mới tương ứng
```

Nếu ngân sách thu hút không đổi nhưng chuyển đổi giảm, CAC trên mỗi người mua tăng. Không nên lấy doanh thu tăng để bỏ qua hiện tượng này.

Phải nêu CAC chỉ gồm quảng cáo hay gồm cả nhân sự bán hàng, hoa hồng và công cụ. Với chu kỳ bán hàng dài, chi phí phát sinh kỳ này có thể tạo khách ở kỳ sau; chia đơn giản chi phí tháng này cho khách mới tháng này có thể gây lệch.

Không trừ hai lần một khoản: nếu hoa hồng đã tính trong CAC thì không tiếp tục trừ lại như một khoản phục vụ của cùng mô hình mà không điều chỉnh.

### 5.3. Đo giá trị cohort trước khi gọi là LTV

Với một người mua ban đầu, đóng góp kỳ vọng trong `H` kỳ có thể mô tả:

```text
G_H = Tổng theo t từ 1 đến H của:
      Xác suất còn trả phí ở kỳ t × Đóng góp bình quân ở kỳ t
```

Đóng góp bình quân ở kỳ `t` là bình quân trên những người còn trả phí trong kỳ đó. Nó có thể thay đổi theo mức sử dụng, nâng gói, hạ gói hoặc chi phí phục vụ. Trong dữ liệu thực tế, cách trực tiếp là cộng đóng góp của cả cohort trong `H` kỳ rồi chia cho số người mua ban đầu.

`G_3` là đóng góp trong ba kỳ, **không phải** giá trị vòng đời đã quan sát đầy đủ. LTV đóng góp cần xét một chân trời đủ dài hoặc dự báo phần chưa quan sát, kèm giả định và sự bất định. Nếu chiết khấu dòng đóng góp tương lai, phải nêu tỷ lệ và quy ước thời điểm chiết khấu.

Công thức rút gọn thường gặp:

```text
LTV đóng góp xấp xỉ = Đóng góp bình quân mỗi tháng / Tỷ lệ churn mỗi tháng
```

Công thức này chỉ phù hợp với mô hình rất đơn giản: đóng góp và xác suất rời bỏ ổn định, khách đồng nhất, chưa xét mở rộng, tái kích hoạt hay chiết khấu. Nó dễ gây hiểu lầm khi cohort còn trẻ, churn thay đổi mạnh theo tuổi hoặc số người rời bỏ rất ít. Không lấy churn tháng “đẹp nhất” để ngoại suy tuổi thọ khách hàng.

### 5.4. Hai thước đo đưa giá trở lại quyết định sản phẩm

**Đóng góp trên một khách đủ điều kiện** kết hợp khả năng mua với giá trị sau mua:

```text
Đóng góp trong H kỳ / khách đủ điều kiện = c × G_H
```

Nếu chi phí thu hút trên mỗi khách đủ điều kiện là `a`, kết quả sau chi phí thu hút là:

```text
Kết quả trong H kỳ / khách đủ điều kiện = c × G_H - a
```

Nếu hai phương án có chi phí thu hút khác nhau, phải dùng `a_A`, `a_B` tương ứng, không chỉ so `c × G_H`.

**Thời gian hoàn vốn CAC** là thời điểm đóng góp tích lũy trên một người mua bù được CAC tương ứng. Cách đáng tin hơn là đọc đường tích lũy theo cohort. `CAC / đóng góp tháng đầu` chỉ là xấp xỉ khi đóng góp hằng tháng ổn định và chưa phản ánh đầy đủ rời bỏ.

Một chính sách có LTV dự báo hấp dẫn nhưng hoàn vốn rất chậm vẫn có thể gây áp lực tiền mặt. Ngược lại, thu trước cả năm có thể làm dòng tiền tốt hơn mà chưa cải thiện lợi nhuận kinh tế. Nên trình bày riêng dòng tiền và kết quả kinh tế theo kỳ.

## 6. Sản phẩm mẫu: giá cao thắng tháng đầu nhưng chưa thắng sau ba tháng

### 6.1. Bối cảnh và giả định

Một sản phẩm phần mềm thuê bao đang cân nhắc tăng giá tháng từ 200.000 lên 250.000 đồng. Các con số sau hoàn toàn giả định để học cách phân tích, không phải chuẩn tham chiếu thị trường.

Thử nghiệm có hai nhánh, mỗi nhánh 10.000 tài khoản mới đủ điều kiện, được phân bổ ngẫu nhiên. Tính năng, kênh thu hút và chu kỳ thanh toán như nhau. Mỗi tài khoản có bảy ngày để trở thành người trả phí. Tất cả người mua được đưa vào bảng đều đã có đủ ba tháng quan sát tính từ lần mua đầu.

Quy ước đơn giản hóa:

- Giá trong bảng là doanh thu thuần tháng của một người còn trả phí; không có giảm giá, hoàn tiền hoặc khoản thuế thu hộ.
- Không nâng gói, hạ gói hay tái kích hoạt trong ba tháng.
- Chi phí phục vụ là 40.000 đồng mỗi khách còn trả phí mỗi tháng, cộng phí thanh toán bằng 3% doanh thu thuần.
- Chi phí thu hút phân bổ là 20 triệu đồng cho mỗi nhánh, phát sinh một lần. Không có khoản thu hút nào nằm trong chi phí phục vụ.
- Giữ chân tháng hai và tháng ba dùng cùng mẫu số là số người mua ban đầu.
- Chưa trừ chi phí cố định và chưa chiết khấu trong ví dụ ngắn hạn này.

| Chỉ tiêu | A: Giá hiện tại | B: Giá mới |
|---|---:|---:|
| Tài khoản đủ điều kiện | 10.000 | 10.000 |
| Giá/tháng | 200.000 đ | 250.000 đ |
| Chuyển đổi sang trả phí | 5% | 4,2% |
| Người mua ban đầu | 500 | 420 |
| Giữ chân tháng hai | 80% | 70% |
| Giữ chân tháng ba | 70% | 55% |

### 6.2. Tính tháng đầu

Đóng góp trên mỗi người còn trả phí mỗi tháng:

```text
m_A = 200.000 - 40.000 - 3% × 200.000 = 154.000 đ
m_B = 250.000 - 40.000 - 3% × 250.000 = 202.500 đ
```

| Kết quả tháng đầu | A | B |
|---|---:|---:|
| Doanh thu thuần | 100.000.000 đ | 105.000.000 đ |
| Đóng góp trước chi phí thu hút | 77.000.000 đ | 85.050.000 đ |
| CAC | 40.000 đ | khoảng 47.619 đ |
| Đóng góp/người đủ điều kiện | 7.700 đ | 8.505 đ |

Nhánh B mất 16% người mua so với A nhưng doanh thu tháng đầu tăng 5%, đóng góp tháng đầu tăng khoảng 10,5%. Chuyển đổi giảm không đồng nghĩa tăng giá thất bại.

Mức chuyển đổi hòa vốn đóng góp kỳ đầu của B:

```text
c_B tối thiểu = 5% × 154.000 / 202.500 ≈ 3,802%
```

Chuyển đổi 4,2% vượt ngưỡng này. Nhưng đây mới là tháng đầu.

### 6.3. Mở rộng đến ba tháng

Số người còn trả phí:

- A: tháng một 500, tháng hai `500 × 80% = 400`, tháng ba `500 × 70% = 350`.
- B: tháng một 420, tháng hai `420 × 70% = 294`, tháng ba `420 × 55% = 231`.

Không nhân thêm 80% vào 70% của A, vì 70% đã được định nghĩa trên cohort ban đầu. Nếu dữ liệu là giữ chân có điều kiện từ tháng trước thì mới cần nhân chuỗi xác suất tương ứng.

| Đóng góp trước chi phí thu hút | A | B |
|---|---:|---:|
| Tháng một | 77.000.000 đ | 85.050.000 đ |
| Tháng hai | 61.600.000 đ | 59.535.000 đ |
| Tháng ba | 53.900.000 đ | 46.777.500 đ |
| Tổng ba tháng | 192.500.000 đ | 191.362.500 đ |
| Trừ chi phí thu hút một lần | 20.000.000 đ | 20.000.000 đ |
| Còn lại sau thu hút, trước chi phí cố định | 172.500.000 đ | 171.362.500 đ |

Đóng góp ba tháng trên mỗi người mua ban đầu:

```text
G_3,A = 154.000 × (1 + 0,80 + 0,70) = 385.000 đ
G_3,B = 202.500 × (1 + 0,70 + 0,55) = 455.625 đ
```

Nhánh B vẫn tạo nhiều đóng góp hơn trên **mỗi người mua**. Tuy nhiên, khi đưa cả những người không mua vào mẫu số:

```text
A: 5% × 385.000 = 19.250 đ / tài khoản đủ điều kiện
B: 4,2% × 455.625 = 19.136,25 đ / tài khoản đủ điều kiện
```

Với chi phí thu hút bằng nhau trên mỗi tài khoản đủ điều kiện, thứ tự này không đổi sau khi trừ khoản thu hút. Trên kết quả quan sát ba tháng, B thấp hơn A một chút.

Mức chuyển đổi hòa vốn ba tháng, giữ nguyên các đường giữ chân giả định trong bảng:

```text
c_B tối thiểu = 5% × 385.000 / 455.625 ≈ 4,225%
```

B đạt ngưỡng hòa vốn tháng đầu nhưng chưa đạt ngưỡng ba tháng. Đây là lý do phải gắn quyết định giá với một chân trời thời gian rõ ràng.

### 6.4. Kết luận đúng mức bằng chứng

Không nên kết luận “chắc chắn giữ A” chỉ vì tổng đóng góp của A cao hơn trong bảng. Chênh lệch ba tháng nhỏ; còn cần ước lượng sự bất định từ dữ liệu cấp tài khoản, xem các cohort tiếp theo và kết quả ngoài ba tháng.

Một kết luận phù hợp hơn:

> Giá mới cải thiện đóng góp tháng đầu, nhưng lợi thế không còn ở mốc ba tháng trong dữ liệu quan sát. Chưa có căn cứ triển khai đại trà chỉ từ kết quả này. Cần đánh giá độ bất định, kiểm tra nguyên nhân giữ chân thấp và quan sát thêm theo tiêu chí đã định.

Cũng chưa thể nói “giá mới làm cùng một khách hàng rời bỏ sớm hơn”. Người mua trong hai nhánh là hai tập đã tự chọn khác nhau sau phân bổ. Kết quả trên toàn bộ người được phân bổ phản ánh hiệu quả của chính sách; so sánh riêng người mua chủ yếu giúp chẩn đoán cơ chế.

### 6.5. Đầu ra hoàn chỉnh: phiếu quyết định giá

Phiếu sau chuyển các phép tính thành quyết định có người phụ trách và điều kiện đọc lại. Đây là sản phẩm đầu ra của tình huống giả định, không phải quy tắc đã đăng ký trước một thử nghiệm thật.

| Trường quyết định | Nội dung đã điền |
|---|---|
| Phạm vi | Tài khoản mới đủ điều kiện trong thử nghiệm; giữ nguyên gói và thanh toán tháng. Không áp dụng kết quả này cho khách hiện hữu. |
| Quyết định hiện tại | Chưa mở rộng giá 250.000 đ. Giữ chính sách hiện tại cho tài khoản ngoài thử nghiệm; nhóm đã tham gia tiếp tục theo điều kiện đã thông báo. |
| Bằng chứng chính | Đóng góp ba tháng/tài khoản đủ điều kiện: A = 19.250 đ, B = 19.136,25 đ trước thu hút; sau thu hút lần lượt 17.250 đ và 17.136,25 đ. Chênh lệch B − A = −113,75 đ/tài khoản. |
| Tín hiệu chẩn đoán | B có chuyển đổi 4,2% so với 5%; giữ chân tháng ba 55% so với 70%. Đây là tín hiệu về cơ cấu người mua hoặc trải nghiệm cần kiểm tra, không kết luận nhân quả riêng trên người mua. |
| Giới hạn và cổng chưa đạt | Chưa có khoảng bất định của đóng góp, dữ liệu hoàn tiền/khiếu nại và kết quả sau tháng ba. Cổng bằng chứng để mở rộng hiện chưa đạt; không điền các trường thiếu bằng số 0. |
| Việc tiếp theo và chủ trì | Nhóm dữ liệu kiểm toán phân bổ, tính đóng góp cấp tài khoản và khoảng bất định; PM cùng nghiên cứu người dùng rà lý do không mua/không gia hạn, nhóm thanh toán đối chiếu lỗi thu tiền. |
| Mốc đọc lại và điều kiện quyết định | Đọc tiếp khi toàn bộ cohort trong báo cáo đủ sáu tháng kể từ lần mua đầu và hoàn tất kiểm toán. Trước khi mở rộng, chốt mức cải thiện tối thiểu, phương pháp suy luận và ngưỡng bảo vệ cho vòng kiểm chứng tiếp; không chọn chúng sau khi thấy nhánh thắng. |

**Ba điểm phân tích thiết kế:**

1. **Chọn mẫu số toàn bộ tài khoản đủ điều kiện:** giữ cả người không mua trong báo cáo chính vì giá làm thay đổi khả năng mua. Nếu chỉ chọn người mua, B có vẻ thắng với 455.625 đ/người mua nhưng bỏ mất tổn thất chuyển đổi.
2. **Giữ hai chân trời tháng đầu và ba tháng:** tháng đầu giúp chẩn đoán tác động trực tiếp, còn tích lũy phản ánh gia hạn. Không gộp chúng thành một kết luận “doanh thu tốt nên triển khai”. Mốc sáu tháng là lần đọc bổ sung, không tự biến việc kéo dài quan sát thành bằng chứng xác nhận.
3. **Tách cổng kinh tế, chất lượng dữ liệu và trải nghiệm:** số đóng góp tốt không cho phép bỏ qua thu tiền lỗi hoặc khiếu nại. Trạng thái “thiếu dữ liệu” giữ cổng đóng và dẫn đến việc cần làm cụ thể, thay vì mặc định an toàn.

**Nhánh ngoại lệ có thể nghiệm thu:**

| Given | When | Then |
|---|---|---|
| Một nhóm B mới chỉ đủ 45 ngày quan sát | Chuẩn bị bảng kết quả tháng ba | Gắn nhãn “chưa đủ tuổi”; không gán giữ chân bằng 0 hay 100%, không trộn vào bảng ba tháng trưởng thành. Báo cáo riêng phạm vi bị thiếu. |
| Chi phí phục vụ B thiếu do lỗi ghi nhận | Tổng hợp đóng góp | Chặn quyết định mở rộng, đối soát chi phí rồi tính lại cả mức hòa vốn. Không lấy chi phí A thay thế mà không nêu giả định và phân tích độ nhạy. |
| B tăng lỗi thu tiền hoặc phát sinh tổn hại nghiêm trọng cho khách | Có tín hiệu bảo vệ được xác minh | Tạm dừng tuyển thêm vào nhánh theo quy tắc ứng phó đã duyệt, sửa lỗi và báo phạm vi ảnh hưởng; không âm thầm chuyển người giữa nhánh hoặc bỏ các tài khoản lỗi khỏi phân tích chính. |

## 7. Thiết kế kiểm chứng để học được điều gì đó đáng tin

### 7.1. Bắt đầu từ giả thuyết và quy tắc quyết định

Một giả thuyết đủ cụ thể:

> Với tài khoản mới của phân khúc doanh nghiệp nhỏ, tăng giá tháng và giữ nguyên gói sẽ tăng đóng góp tích lũy 90 ngày trên mỗi tài khoản đủ điều kiện, mà không làm các chỉ số bảo vệ trải nghiệm vượt ngưỡng chấp nhận.

Trước khi chạy, chốt:

- Mục tiêu kinh tế và mức cải thiện tối thiểu đáng để triển khai.
- Chỉ số chính, mẫu số và chân trời quan sát.
- Chỉ số bảo vệ: hoàn tiền, lỗi thanh toán, khiếu nại, giữ chân, kích hoạt giá trị cốt lõi.
- Ngưỡng phải dừng sớm vì ảnh hưởng khách hàng.
- Quy mô mẫu và thời gian dự kiến, có xét chu kỳ mua và gia hạn.
- Các phân khúc sẽ phân tích, tránh tìm nhóm thắng sau khi đã xem rất nhiều lát cắt.
- Điều kiện mở rộng, tiếp tục quan sát hoặc quay lại chính sách cũ.

Không có một ngưỡng churn, hoàn vốn hoặc LTV/CAC đúng cho mọi sản phẩm. Ngưỡng phải phù hợp mô hình chi phí, nguồn tiền, rủi ro và cam kết với khách hàng của sản phẩm cụ thể.

### 7.2. Phân bổ ở cấp tránh lẫn giá

Với sản phẩm B2B, phân bổ theo tổ chức thường hợp lý hơn theo từng người trong cùng tổ chức. Nếu hai nhân viên thấy hai giá khác nhau rồi cùng mua một hợp đồng, việc đo lường và trải nghiệm đều có vấn đề.

Cần kiểm tra:

- Một tài khoản có bị chuyển nhánh khi đổi thiết bị hoặc đăng nhập không?
- Đội bán hàng có áp chiết khấu khác nhau giữa các nhánh không?
- Người dùng có nhìn thấy hoặc chia sẻ giá của nhánh khác không?
- Tỷ lệ phân bổ thực tế có lệch bất thường so với kế hoạch không?
- Việc ghi nhận thanh toán có trễ hoặc bị thiếu ở riêng một nhánh không?

Thực thi chính sách phải minh bạch về điều kiện, phù hợp các cam kết hiện có và được rà soát theo yêu cầu áp dụng cho sản phẩm. Không tạo phí ẩn, cản trở hủy hoặc sử dụng so sánh giá gây hiểu nhầm để làm đẹp chỉ số.

### 7.3. Ưu tiên phân tích theo phân bổ ban đầu

Phân tích theo phân bổ ban đầu, thường gọi là intention-to-treat, giữ tài khoản trong nhánh được phân bổ kể cả họ không mua. Cách này trả lời chính sách giá mới tạo kết quả gì khi áp dụng cho tập mục tiêu.

Chỉ lọc người đã mua rồi so lợi nhuận/người mua có thể làm mất tác động lên chuyển đổi. Chỉ lọc người đã dùng nhiều rồi so giữ chân còn làm mẫu lệch mạnh hơn.

Các phân tích theo người thực sự thấy giá hoặc theo người mua vẫn hữu ích, nhưng cần ghi rõ là phân tích bổ sung và điều kiện lựa chọn mẫu.

### 7.4. Định lượng sự bất định ở đúng cấp

Không chỉ báo một tỷ lệ tăng hoặc giảm. Với chỉ số chính, cần khoảng tin cậy hoặc một cách lượng hóa bất định phù hợp đã thống nhất trước.

Một vài nguyên tắc:

- Phân bổ theo tổ chức thì phân tích phải tôn trọng tổ chức là đơn vị độc lập; không xem từng ghế như một quan sát độc lập.
- Doanh thu và đóng góp thường lệch mạnh vì một số ít khách lớn. Không thể dùng khoảng tin cậy của tỷ lệ chuyển đổi thay cho bất định của lợi nhuận.
- Có thể ước lượng chênh lệch đóng góp trên tài khoản bằng phương pháp phù hợp như bootstrap ở cấp đơn vị phân bổ.
- Mỗi ngày nhìn kết quả rồi dừng ngay lúc “đạt ý nghĩa” có thể làm tăng kết luận sai nếu không có thiết kế kiểm định tuần tự phù hợp.
- “Chưa thấy khác biệt rõ” không chứng minh hai mức giá tương đương. Có thể mẫu chưa đủ hoặc thời gian chưa đủ dài.

Kích thước hiệu ứng cũng quan trọng. Một thay đổi rất nhỏ nhưng dễ phát hiện trên tập lớn có thể không đủ bù chi phí triển khai, rủi ro truyền thông hoặc độ phức tạp hỗ trợ.

### 7.5. Khi không thể ngẫu nhiên hóa

Trong bán hàng doanh nghiệp hoặc khi có cam kết hợp đồng, không phải lúc nào cũng chạy A/B được. Có thể triển khai theo đợt, giữ nhóm so sánh hợp lý và kết hợp phỏng vấn, win/loss cùng dữ liệu định lượng.

Tuy nhiên, so trước và sau dễ bị nhiễu bởi mùa vụ, chất lượng lead, chiến dịch quảng cáo, thay đổi sản phẩm hoặc hành động của đối thủ. Các phương pháp như khác biệt-trong-khác-biệt cần giả định và kiểm tra phù hợp, không tự biến một triển khai không ngẫu nhiên thành bằng chứng chắc chắn.

Trong báo cáo, gọi đúng mức bằng chứng: “quan sát đi cùng”, “ước tính dưới các giả định” hay “tác động từ thử nghiệm ngẫu nhiên”.

## 8. Chẩn đoán khi chỉ số đi ngược nhau

| Tín hiệu quan sát | Giả thuyết cần kiểm tra | Dữ liệu hoặc bước tiếp theo |
|---|---|---|
| Chuyển đổi giảm, đóng góp/khách đủ điều kiện tăng | Phần tăng giá bù được số người không mua | Đường giữ chân, chi phí phục vụ, kết quả sau gia hạn |
| Chuyển đổi tăng, đóng góp giảm | Giảm giá quá sâu hoặc thu hút khách dùng tài nguyên cao | Doanh thu thuần, mức dùng, hỗ trợ, chi phí trực tiếp |
| Người mua mới giữ chân tốt hơn, tổng đóng góp giảm | Giá lọc tập khách tốt hơn nhưng mất quá nhiều người mua | Chuyển đổi và đóng góp theo toàn bộ tập đủ điều kiện |
| NRR tăng, số khách và mức dùng giảm | Tăng giá che khuất sự thu hẹp nền khách hàng | GRR, giữ chân khách, phần tăng do giá, hành vi cốt lõi |
| Tháng đầu tốt, sau gia hạn xấu | Kỳ vọng tăng hoặc giá trị nhận được chưa theo kịp giá | Lý do hủy, thời điểm mất sử dụng, chất lượng onboarding |
| Hoàn tất thanh toán giảm đột ngột | Có thể là lỗi thanh toán chứ không chỉ do mức giá | Mã lỗi, thiết bị, phương thức, phiên bản checkout |
| Hóa đơn giảm ở gói tính theo mức dùng | Khách chủ động hạn chế dùng vì sợ chi phí | Mức dùng, giới hạn tự đặt, phản hồi về dự đoán hóa đơn |

Bảng là danh sách giả thuyết, không phải kết luận tự động. Phỏng vấn người không mua và người hủy giúp giải thích cơ chế, nhưng mẫu tự nguyện trả lời có thể lệch. Không coi số lần nhắc “đắt” trong vài cuộc phỏng vấn là ước lượng tỷ lệ toàn thị trường.

### Phân khúc để tìm cơ chế, không để hợp thức hóa quyết định có sẵn

Có thể phân tích theo quy mô tổ chức, nhu cầu chính, mức sử dụng dự kiến hoặc kênh thu hút đã xác định trước. Ví dụ, khách dùng ít có thể không thấy đáng tiền ở gói chung, trong khi khách dùng nhiều tạo chi phí cao cần hạn mức rõ hơn.

Nếu một phân khúc mới được phát hiện sau khi xem dữ liệu, nên coi kết quả là giả thuyết cho vòng kiểm chứng tiếp theo. Tránh chọn nhóm rất nhỏ chỉ vì tỷ lệ đẹp hoặc dùng thuộc tính nhạy cảm không cần thiết để quyết định giá.

Hướng xử lý có thể là làm rõ giá trị, cải thiện onboarding, đổi hạn mức, thêm lựa chọn gói phù hợp hoặc giữ giá. Không phải mọi kết quả xấu đều có đáp án là giảm giá.

## 9. Chuyển phân tích thành quyết định sản phẩm

Một bản quyết định ngắn cần có năm phần:

1. **Quyết định cần đưa ra:** áp dụng cho ai, giá hoặc cấu trúc gói nào, từ thời điểm nào.
2. **Bằng chứng:** chỉ số chính theo cùng mẫu số và thời gian, chỉ số bảo vệ, chi phí và phân khúc liên quan.
3. **Giới hạn:** cohort chưa đủ tuổi, bất định lớn, dữ liệu thiếu hoặc giả định dự báo.
4. **Lựa chọn:** giữ chính sách cũ, mở rộng có kiểm soát, thử lại hoặc thay đổi đề xuất giá trị.
5. **Điều kiện theo dõi:** ai chịu trách nhiệm, mốc đọc tiếp, dấu hiệu phải tạm dừng hoặc quay lại.

Ví dụ diễn đạt dựa trên tình huống ở mục 6:

> Chưa triển khai giá 250.000 đồng trên toàn bộ tài khoản mới. Đóng góp kỳ đầu tăng nhưng đóng góp tích lũy ba tháng trên tài khoản đủ điều kiện chưa vượt giá hiện tại. Tỷ lệ giữ chân của người mua thấp hơn là tín hiệu cần chẩn đoán, chưa phải bằng chứng về tác động lên cùng một tập người mua. Nhóm sản phẩm và dữ liệu sẽ kiểm tra chất lượng phép đo, lượng hóa bất định và đọc tiếp ở mốc quan sát đã chốt; nhóm nghiên cứu tìm hiểu kỳ vọng giá trị và lý do không gia hạn.

Nếu sau này triển khai, tách khách mới khỏi khách hiện hữu. Khách hiện hữu có lịch sử sử dụng, kỳ vọng và cam kết khác. Kết quả thử trên khách mới không tự động suy rộng sang tăng giá khi gia hạn cho toàn bộ khách cũ. Cần kế hoạch thông báo, hỗ trợ, đo lường và xử lý theo đúng điều kiện áp dụng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ so đóng góp/người mua rồi chọn B | Lọc theo hành vi xảy ra sau phân bổ; bỏ qua người bị mất ở bước chuyển đổi nên đánh giá quá cao chính sách | Báo cáo chính `c × G_H − a` trên toàn bộ đơn vị đủ điều kiện được phân bổ; giữ báo cáo người mua ở phần chẩn đoán. |
| Gọi giảm từ 5% xuống 4,2% là “giảm 0,8%” | Trộn điểm phần trăm với thay đổi tương đối, dễ làm nhẹ mức mất khách | Ghi “giảm 0,8 điểm phần trăm, tương đương giảm tương đối 16%”, kèm hai mức đầu/cuối. |
| So giữ chân tháng ba của A với giữ chân tháng một của B | Cohort khác tuổi làm kết quả không so sánh được; khách chưa đủ thời gian bị tính sai | Lập bảng theo tuổi kể từ lần mua đầu; đánh dấu chưa quan sát và chỉ so các ô cùng tuổi đã trưởng thành. |
| Chọn giá mới vì doanh thu tháng đầu tăng | Bỏ chi phí phục vụ và rời bỏ ở kỳ gia hạn, có thể triển khai phương án đóng góp thấp hơn | Tính doanh thu thuần, đóng góp tích lũy và mức hòa vốn ở cùng chân trời đã chốt; trong mục 6, kiểm tra cả ngưỡng 3,802% và 4,225%. |
| Vừa trừ phí giao dịch trong chi phí trực tiếp vừa trừ riêng lần nữa | Định nghĩa chi phí không thống nhất khiến đóng góp bị hạ giả tạo hoặc lệch giữa nhánh | Lập danh mục chi phí loại trừ lẫn nhau. Nếu 60.000 đ đã gồm phí giao dịch thì không trừ thêm 3%; ghi khoản thu hút riêng và trừ một lần. |
| Kết luận “B chắc chắn thắng” từ một chênh lệch điểm hoặc dừng ngay khi có kết quả đẹp | Bỏ bất định, cỡ mẫu và kế hoạch đọc dữ liệu; tăng nguy cơ kết luận sai | Dùng đơn vị phân bổ để lượng hóa bất định, tuân thủ mốc đọc hoặc thiết kế tuần tự đã thống nhất; nếu bằng chứng chưa đủ thì giữ trạng thái chưa kết luận. |
| Tăng giá đồng thời thêm tính năng rồi tuyên bố đo được tác động riêng của giá | Hai biến can thiệp lẫn nhau; đội sản phẩm không biết yếu tố nào cần giữ | Giữ các yếu tố khác cố định nếu muốn học về giá, hoặc đặt tên kết quả là tác động của toàn bộ chính sách giá và đóng gói mới. |

## Bài thực hành

Các bài dưới đây độc lập, dùng dữ liệu giả định riêng và không cộng dồn với sản phẩm mẫu. Làm lần lượt từ phép đo cơ bản đến xử lý dữ liệu thiếu, điều kiện hòa vốn và báo cáo tổng hợp.

### Bài 1. Chuyển đổi giảm nhưng đóng góp có thể tăng

Mỗi nhánh có 2.000 tài khoản đủ điều kiện, cùng cửa sổ mua bảy ngày. A có 120 người mua, giá thuần kỳ đầu 100.000 đ và chi phí phục vụ 20.000 đ/người mua. B có 110 người mua, giá thuần 120.000 đ và chi phí phục vụ 30.000 đ/người mua. Chi phí phục vụ đã gồm phí thanh toán; chưa xét giữ chân và chi phí thu hút.

**Đầu ra:** lập bảng chuyển đổi, doanh thu, đóng góp và đóng góp/tài khoản đủ điều kiện của hai nhánh; tính mức giảm chuyển đổi theo điểm phần trăm và tương đối; kết luận giới hạn trong kỳ đầu.

### Bài 2. Cohort chưa trưởng thành và lỗi thu tiền

A có 80 người mua ban đầu, tất cả đủ 90 ngày, trong đó 58 người còn trả phí tại ngày 90. B cũng có 80 người mua ban đầu nhưng mới đủ 30 ngày, có 65 người còn trả phí. Trong 15 tài khoản B đã kết thúc quyền trả phí, bốn tài khoản có lỗi thu tiền được ghi nhận nhưng chưa biết ý định hủy; mỗi tài khoản chỉ được đếm một lần.

**Đầu ra:** tính giữ chân quan sát được ở đúng tuổi mỗi nhánh; chỉ ra ô ngày 90 nào chưa thể điền; viết hai giả thuyết cạnh tranh và tối thiểu ba trường dữ liệu cần bổ sung trước khi quy nguyên nhân cho giá. Không được giả định 15 tài khoản đều tự nguyện hủy.

### Bài 3. Hòa vốn khi chi phí thu hút khác nhau

Một ca độc lập có `c_A = 4%`, đóng góp ba tháng/người mua ban đầu `G_A = 500.000 đ`, `G_B = 650.000 đ`; chi phí thu hút/tài khoản đủ điều kiện `a_A = 10.000 đ`, `a_B = 15.000 đ`. B đạt chuyển đổi 3,7%. Các dữ kiện là giá trị kỳ vọng phục vụ bài tính, không có chi phí nào ngoài phạm vi đã nêu.

**Đầu ra:** suy ra công thức chuyển đổi hòa vốn của B từ `c_B × G_B − a_B = c_A × G_A − a_A`; tính kết quả sau thu hút/tài khoản của hai nhánh; nêu quyết định điểm và điều kiện kiểm chứng thêm. Xử lý thêm nhánh biên `G_B = 0` khi A vẫn tạo kết quả dương như trên.

### Bài 4. Tổng hợp thành bản quyết định giá

**Đề bài:**

Một sản phẩm thuê bao thử hai mức giá tháng, giữ nguyên tính năng. Các số liệu giả định dưới đây đã được quan sát đầy đủ ba tháng; không có nâng/hạ gói, tái kích hoạt, hoàn tiền hay thuế thu hộ.

Mỗi nhánh có 1.000 tài khoản đủ điều kiện. Chi phí thu hút là 5 triệu đồng/nhánh. Chi phí phục vụ trực tiếp **đã gồm mọi phí giao dịch** là 60.000 đồng/người còn trả phí/tháng, không trừ thêm khoản phí nào khác. Chưa xét chiết khấu và chi phí cố định.

| Dữ kiện | A | B |
|---|---:|---:|
| Giá thuần/tháng | 300.000 đ | 360.000 đ |
| Chuyển đổi | 4% | 3,5% |
| Giữ chân tháng hai, trên người mua ban đầu | 80% | 75% |
| Giữ chân tháng ba, trên người mua ban đầu | 65% | 60% |

Hãy tự tính trước khi đọc phần đối chiếu:

1. Số người mua ban đầu, đóng góp/người còn trả phí/tháng và CAC của mỗi nhánh.
2. Đóng góp ba tháng trên một người mua ban đầu, trên một tài khoản đủ điều kiện và tổng đóng góp sau chi phí thu hút.
3. Mức chuyển đổi tối thiểu của B để hòa vốn đóng góp ba tháng với A, nếu giữ nguyên đường giữ chân của B và chi phí thu hút hai nhánh bằng nhau.
4. Có thể kết luận B là phương án thắng để triển khai ngay không? Nêu ba thông tin còn cần xem, rồi viết bản quyết định năm phần: phạm vi, bằng chứng, giới hạn, lựa chọn hiện tại và điều kiện theo dõi.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án bốn bài thực hành sau khi tự giải</summary>

**Bài 1:**

| Kết quả kỳ đầu | A | B |
|---|---:|---:|
| Chuyển đổi | 6% | 5,5% |
| Doanh thu thuần | 12.000.000 đ | 13.200.000 đ |
| Đóng góp/người mua | 80.000 đ | 90.000 đ |
| Tổng đóng góp | 9.600.000 đ | 9.900.000 đ |
| Đóng góp/tài khoản đủ điều kiện | 4.800 đ | 4.950 đ |

Chuyển đổi giảm `5,5% − 6% = −0,5 điểm phần trăm`, hay `(5,5 / 6 − 1) × 100% ≈ −8,33%` tương đối. B có đóng góp kỳ đầu cao hơn 150 đ/tài khoản, vì phần tăng đóng góp/người mua bù được số người không mua. Chưa kết luận B tốt hơn dài hạn vì thiếu giữ chân, chi phí thu hút và sự bất định.

**Bài 2:** A có giữ chân ngày 90 là `58 / 80 = 72,5%`; B có giữ chân ngày 30 là `65 / 80 = 81,25%`. Ô B ngày 90 phải ghi “chưa đủ tuổi quan sát”; không lấy 81,25% hoặc 0% thay thế. Hai giả thuyết là khách chủ động không gia hạn vì không thấy đáng tiền và khách muốn tiếp tục nhưng bị lỗi thu tiền. Cần bổ sung ngày bắt đầu trả phí, thời điểm hủy/hết quyền, trạng thái từng lần thu tiền và khôi phục sau thử lại, cùng lý do hủy do khách xác nhận. Bốn tài khoản lỗi chưa chứng minh bốn ca rời bỏ không tự nguyện vì một khách có thể đồng thời muốn hủy; cần đối chiếu cấp tài khoản và cửa sổ xử lý thống nhất.

**Bài 3:** Với `G_B > 0`, mức hòa vốn là:

```text
c_B tối thiểu = (c_A × G_A − a_A + a_B) / G_B
              = (4% × 500.000 − 10.000 + 15.000) / 650.000
              ≈ 3,846%

A sau thu hút = 4% × 500.000 − 10.000 = 10.000 đ/tài khoản
B sau thu hút = 3,7% × 650.000 − 15.000 = 9.050 đ/tài khoản
```

B thấp hơn A 950 đ/tài khoản ở ước lượng điểm, nên chưa có lý do kinh tế từ bộ số này để chọn B. Cần kiểm tra bất định, độ trưởng thành cohort và chỉ số bảo vệ trước quyết định thực tế. Chi phí thu hút chênh lệch làm công thức chỉ dùng `c_A × G_A / G_B` không còn đủ. Nếu `G_B = 0`, B luôn tạo `−15.000 đ/tài khoản` bất kể chuyển đổi, không thể hòa vốn với kết quả dương 10.000 đ của A; không được chia cho 0. Với `G_B > 0` nhưng ngưỡng tính ra vượt 100%, cũng không có chuyển đổi khả thi theo các giả định ấy.

**Bài 4, câu 1:**


```text
Người mua A = 1.000 × 4% = 40
Người mua B = 1.000 × 3,5% = 35

m_A = 300.000 - 60.000 = 240.000 đ
m_B = 360.000 - 60.000 = 300.000 đ

CAC_A = 5.000.000 / 40 = 125.000 đ
CAC_B = 5.000.000 / 35 ≈ 142.857 đ
```

**Bài 4, câu 2:**

```text
G_3,A = 240.000 × (1 + 0,80 + 0,65) = 588.000 đ
G_3,B = 300.000 × (1 + 0,75 + 0,60) = 705.000 đ

Đóng góp / tài khoản đủ điều kiện:
A = 4% × 588.000 = 23.520 đ
B = 3,5% × 705.000 = 24.675 đ

Tổng đóng góp ba tháng sau thu hút:
A = 1.000 × 23.520 - 5.000.000 = 18.520.000 đ
B = 1.000 × 24.675 - 5.000.000 = 19.675.000 đ
```

Ở quy mô nhỏ này, các tỷ lệ giữ chân có thể hiểu là ước lượng kỳ vọng dùng trong bài tính; không yêu cầu số khách thực tế sau từng mốc phải khớp các tích số lẻ. Khi phân tích dữ liệu thật, dùng số đếm thực và tỷ lệ tương ứng, không tạo thêm khách hàng bằng cách làm tròn từng bước.

**Bài 4, câu 3:**

```text
c_B tối thiểu = 4% × 588.000 / 705.000 ≈ 3,336%
```

Chuyển đổi quan sát 3,5% cao hơn mức hòa vốn này. B có kết quả điểm tốt hơn về đóng góp ba tháng trên tập đủ điều kiện, dù giữ chân của người mua thấp hơn.

**Bài 4, câu 4:** Chưa đủ để tự động triển khai. Cần xem ít nhất:

- Sự bất định của chênh lệch đóng góp trên đơn vị phân bổ; số người mua trong ví dụ còn ít.
- Chỉ số bảo vệ và bằng chứng về trải nghiệm, khiếu nại, mức sử dụng hoặc nguyên nhân rời bỏ.
- Kết quả ở các cohort tiếp theo, các kỳ gia hạn sau tháng ba và mức độ phù hợp với tập sẽ triển khai.

Có thể đề xuất mở rộng có kiểm soát nếu phù hợp quy tắc quyết định đã định trước. Không nên gọi tổng ba tháng là LTV hoàn chỉnh hoặc suy rộng thẳng sang khách hiện hữu.

Một bản quyết định năm phần có thể viết:

1. **Phạm vi:** tài khoản mới thuộc tập đủ điều kiện của thử nghiệm này, không phải khách hiện hữu.
2. **Bằng chứng:** B đạt 24.675 đ so với A 23.520 đ đóng góp ba tháng/tài khoản trước thu hút; sau thu hút là 19.675 đ so với 18.520 đ, chênh lệch điểm 1.155 đ/tài khoản.
3. **Giới hạn:** số người mua 35–40 mỗi nhánh còn nhỏ; chưa có bất định và chỉ số bảo vệ. Các tỷ lệ trong bài là ước lượng kỳ vọng, không phải hồ sơ giao dịch để tự dựng khoảng tin cậy.
4. **Lựa chọn:** chưa tuyên bố B thắng để triển khai đại trà; duy trì chính sách ngoài thử nghiệm trong khi kiểm chứng các cổng còn thiếu.
5. **Theo dõi:** nhóm dữ liệu xác minh dữ liệu cấp tài khoản và bất định, PM kiểm tra trải nghiệm và các kỳ gia hạn tiếp; chỉ bàn mở rộng khi đủ bằng chứng và đạt quy tắc đã thống nhất trước.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giữ chân của riêng người mua tăng sau tăng giá vẫn chưa chứng minh giá làm cùng một tập khách trung thành hơn?
2. Phân tích theo phân bổ ban đầu khác gì việc chỉ phân tích người đã thấy trang giá hoặc đã mua?
3. NRR vượt 100% nhưng số khách trả phí giảm có mâu thuẫn không? Cần đọc thêm chỉ số nào?
4. Khi nào có thể dùng công thức `đóng góp tháng / churn tháng` để xấp xỉ LTV, và vì sao không lấy churn của tháng đẹp nhất?
5. Thu trước cả năm cải thiện tiền mặt có đồng nghĩa cải thiện lợi nhuận kinh tế tháng đầu không?
6. Khi khoảng bất định của chênh lệch đóng góp còn rộng và bao gồm 0, có thể nói hai mức giá tương đương không? Vì sao?

<details>
<summary>Mở đáp án sáu câu hỏi tự kiểm tra</summary>

1. **Chưa chứng minh được**, vì giá có thể loại bớt khách ít nhu cầu và thay đổi cơ cấu người mua. So sánh nhóm tự chọn sau can thiệp không tách được tác động trên cùng người; cần đọc hiệu quả chính sách trên toàn bộ đơn vị được phân bổ và dùng nghiên cứu bổ sung để chẩn đoán.
2. **Phân bổ ban đầu giữ nguyên toàn bộ tập được phân bổ**, kể cả người không xem hay không mua, nên không làm mất tác động của giá ở đầu phễu. Lọc người đã thấy giá hoặc đã mua có thể tạo mẫu chọn sau can thiệp; các báo cáo đó chỉ bổ sung và cần nêu rõ điều kiện lọc.
3. **Không mâu thuẫn:** giá tăng hoặc mở rộng ở khách còn lại có thể bù doanh thu bị mất do số khách giảm. Đọc thêm GRR, giữ chân khách, mức sử dụng và tách phần MRR tăng do giá khỏi phần tăng do mua thêm để không nhầm thu nhiều tiền với tạo nhiều giá trị.
4. **Chỉ là xấp xỉ trong mô hình đơn giản**, với đóng góp và xác suất rời bỏ ổn định, tập khách tương đối đồng nhất, chưa xét mở rộng, tái kích hoạt hay chiết khấu. Chọn tháng churn thấp nhất thường làm tuổi thọ bị phóng đại; nên dùng đường cohort và trình bày giả định thay vì gọi ba tháng là cả vòng đời.
5. **Không đồng nghĩa**, vì tiền thu trước còn gắn với nghĩa vụ phục vụ những tháng sau. Cần tách dòng tiền, doanh thu theo kỳ và chi phí phục vụ; một hợp đồng thu trước nhiều vẫn có thể có đóng góp thấp nếu giá giảm sâu hoặc chi phí cao.
6. **Chưa thể nói tương đương**, vì chưa đủ chính xác để loại trừ cả lợi ích lẫn thiệt hại đáng kể. Muốn kết luận tương đương cần thiết kế phù hợp với biên tương đương đã định trước và đủ lực kiểm định; khoảng rộng chỉ cho biết bằng chứng hiện chưa đủ để chốt.

</details>

## Checklist nghiệm thu

- [ ] Đã ghi rõ tập đủ điều kiện, đơn vị phân bổ, cửa sổ mua và phiên bản giá/gói được thử.
- [ ] Một tổ chức hoặc tài khoản chỉ ở một nhánh ổn định; đã kiểm tra lệch phân bổ và mất dữ liệu giữa nhánh.
- [ ] Chuyển đổi dùng đúng mẫu số, chống đếm trùng và báo riêng điểm phần trăm với thay đổi tương đối.
- [ ] Giữ chân được so ở cùng tuổi cohort; ô chưa đủ tuổi được gắn nhãn, không thay bằng 0 hoặc giữ chân thành công.
- [ ] Giá đã chuẩn hóa tiền tệ, chu kỳ, giảm giá và hoàn tiền; không trộn doanh thu với tiền thu trước hay thuế thu hộ.
- [ ] Phạm vi chi phí phục vụ và thu hút có danh mục rõ ràng; mỗi khoản chỉ trừ một lần.
- [ ] Đã tính đóng góp tích lũy trên toàn bộ tài khoản đủ điều kiện và trừ chi phí thu hút khác nhau đúng từng nhánh.
- [ ] Công thức hòa vốn kiểm tra mẫu số dương, ngưỡng trên 100% và trường hợp đóng góp không dương trước khi diễn giải.
- [ ] Báo cáo phân biệt dữ liệu đã quan sát với dự báo LTV; khoảng bất định dùng đúng cấp phân bổ và mốc đọc đã định.
- [ ] Đã rà chỉ số bảo vệ, lỗi thu tiền, lý do hủy và trường hợp thiếu dữ liệu; có hành động tạm dừng khi cần bảo vệ khách.
- [ ] Bản quyết định có phạm vi, bằng chứng, giới hạn, chủ trì và điều kiện đọc lại; không suy rộng từ khách mới sang khách hiện hữu.
- [ ] Chính sách triển khai minh bạch về giá và điều kiện, không tạo phí ẩn hay gây khó hủy, có kế hoạch hỗ trợ và theo dõi sau triển khai.

## Kết luận

Giá tốt không nhất thiết tạo chuyển đổi cao nhất, doanh thu tháng đầu cao nhất hay tỷ lệ giữ chân cao nhất. Giá phù hợp phải tạo ra giá trị kinh tế bền vững từ đúng tập khách hàng, trong khi giữ được trải nghiệm và lời hứa của sản phẩm.

Thói quen quan trọng là nối đủ chuỗi: **giá → chuyển đổi → giữ chân và mức sử dụng → doanh thu thuần, chi phí → đóng góp theo cohort**. Luôn đọc kết quả trên cùng đơn vị, cùng thời gian và đúng mẫu số; tách phần đã quan sát khỏi phần dự báo, rồi mới quyết định tăng giá, đổi gói hay tiếp tục kiểm chứng.

## Tài liệu tham khảo

1. [OpenStax, Principles of Economics 3e, mục 5.3: Elasticity and Pricing](https://openstax.org/books/principles-economics-3e/pages/5-3-elasticity-and-pricing)
   - Tra cứu quan hệ giữa độ co giãn, thay đổi giá và doanh thu; dùng để phân biệt tối ưu doanh thu với bài toán đóng góp có chi phí trong bài.
2. [Stripe, Subscriber cohorts and cohort retention in Billing](https://support.stripe.com/questions/subscriber-cohorts-and-cohort-retention-in-billing)
   - Tra cứu cách xác lập cohort thuê bao và đọc giữ chân theo thời gian; đối chiếu định nghĩa của công cụ với hợp đồng đo lường riêng trước khi so giá.
3. [Stripe, Revenue retention by cohort in Billing](https://support.stripe.com/questions/revenue-retention-by-cohort-in-billing?locale=en-GB)
   - Tra cứu giữ chân doanh thu theo cohort và sự khác biệt với giữ chân người đăng ký; hỗ trợ chẩn đoán trường hợp doanh thu giữ chân tăng nhưng số khách giảm.
4. [Microsoft Research, Three Key Checklists and Remedies for Trustworthy Analysis of Online Controlled Experiments at Scale](https://www.microsoft.com/en-us/research/publication/three-key-checklists-and-remedies-for-trustworthy-analysis-of-online-controlled-experiments-at-scale/)
   - Tra cứu các kiểm tra chất lượng và biện pháp khắc phục khi phân tích thử nghiệm; áp dụng vào rà soát mất dữ liệu và thiết kế trước khi dùng kết quả thử giá để quyết định.
