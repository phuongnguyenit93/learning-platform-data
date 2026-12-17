# Hiểu cỡ mẫu, mức ý nghĩa, statistical power và minimum detectable effect

> **Trọng tâm bài học:** Chuyển câu hỏi sản phẩm thành thiết kế A/B có cỡ mẫu, mức ý nghĩa, power và MDE nhất quán. **Nguyên tắc cốt lõi:** Chốt thiết kế trước khi xem kết quả, rồi ra quyết định bằng độ lớn hiệu ứng, khoảng bất định và giá trị kinh doanh thay vì chỉ nhìn p-value.

## Mục tiêu học tập

- Phân biệt cỡ mẫu mỗi nhóm với tổng mẫu và xác định đúng đơn vị độc lập.
- Diễn giải đúng mức ý nghĩa, power và MDE, không biến chúng thành xác suất một giả thuyết là thật.
- Tính MDE tuyệt đối, MDE tương đối và ước lượng cỡ mẫu cho hai tỷ lệ độc lập.
- Lập lịch tiếp nhận mẫu, chờ cửa sổ quan sát và xử lý thiếu lưu lượng theo quy tắc định trước.
- Đọc khoảng tin cậy cùng ngưỡng giá trị kinh doanh để đề xuất ra mắt, không ra mắt hoặc kết luận chưa đủ thông tin.

Một nhóm sản phẩm thay màn hình hướng dẫn ban đầu và thấy tỷ lệ kích hoạt tăng từ 10% lên 12%. Đây là cải thiện đủ lớn để ra mắt hay chỉ là dao động do ngẫu nhiên? Câu trả lời phụ thuộc không chỉ vào mức tăng quan sát được mà còn vào số người được thử nghiệm, cách xác định chỉ số và quy tắc phân tích đã chọn trước.

Trong quản lý sản phẩm, thiết kế thử nghiệm tốt giúp kiểm chứng giả thuyết mà không biến một tín hiệu nhiễu thành cam kết trên lộ trình. Bài học này giải thích bốn thành phần liên quan chặt chẽ: **cỡ mẫu**, **mức ý nghĩa**, **statistical power** và **minimum detectable effect**. Mục đích không phải học thuộc một con số người dùng tối thiểu, mà là biết thử nghiệm nào có thể trả lời câu hỏi kinh doanh trong điều kiện lưu lượng thực tế.

## 1. Bắt đầu từ câu hỏi sản phẩm và đại lượng muốn đo

Giả sử một ứng dụng ghi chú muốn kiểm chứng giả thuyết:

> Hướng dẫn bằng một ghi chú mẫu giúp người dùng mới hoàn thành ghi chú đầu tiên nhiều hơn so với hướng dẫn hiện tại.

Có thể thiết kế:

- **Nhóm A:** hướng dẫn hiện tại.
- **Nhóm B:** hướng dẫn bằng ghi chú mẫu.
- **Đơn vị phân nhóm:** người dùng mới đủ điều kiện, phân ngẫu nhiên 1:1.
- **Chỉ số chính:** tỷ lệ người dùng tạo và lưu ít nhất một ghi chú trong vòng 7 ngày kể từ lúc được phân nhóm.
- **Mẫu số:** toàn bộ người dùng đủ điều kiện đã được phân vào từng nhóm, không chỉ những người hoàn tất hướng dẫn.
- **Hiệu ứng cần ước lượng:** chênh lệch tỷ lệ kích hoạt giữa B và A, ký hiệu `Δ = pB − pA`.

Việc chọn chỉ số và cửa sổ quan sát phải đi trước tính cỡ mẫu. Tỷ lệ tạo ghi chú trong một ngày và trong bảy ngày là hai chỉ số khác nhau, có baseline, độ biến động và thời gian chờ dữ liệu khác nhau.

Trong một thiết kế đơn giản, giả thuyết thống kê hai phía là:

```text
H0: pB − pA = 0     (không có chênh lệch)
H1: pB − pA ≠ 0     (có chênh lệch)
```

Kiểm định hai phía có thể phát hiện cả cải thiện và suy giảm. Hướng ra quyết định vẫn là hướng sản phẩm: chỉ ra mắt khi kết quả có ích và các chỉ số bảo vệ không bị ảnh hưởng ngoài giới hạn chấp nhận được.

### Phân biệt phần trăm và điểm phần trăm

Nếu tỷ lệ tăng từ 10% lên 12%:

```text
Chênh lệch tuyệt đối = 12% − 10% = 2 điểm phần trăm
                    = 0,02 khi đưa vào công thức

Mức tăng tương đối  = (12% − 10%) / 10% = 20%
```

Không ghi “MDE = 2%” mà không nói rõ tuyệt đối hay tương đối. Với baseline 10%, tăng tương đối 2% chỉ đưa tỷ lệ lên 10,2%, tức tăng 0,2 điểm phần trăm. Bài toán đó cần nhiều mẫu hơn rất nhiều so với tăng 2 điểm phần trăm.

## 2. Cỡ mẫu là số đơn vị độc lập, không phải số dòng dữ liệu

**Cỡ mẫu** là số đơn vị quan sát phù hợp với cách phân nhóm và phân tích. Nếu phân nhóm theo người dùng thì một người mở ứng dụng 50 lần không tạo ra 50 người dùng độc lập.

| Thiết kế | Đơn vị thường cần tính đến | Sai lầm cần tránh |
|---|---|---|
| Phân nhóm theo người dùng | Người dùng đủ điều kiện | Lấy số phiên làm số người |
| Phân nhóm theo tài khoản doanh nghiệp | Tài khoản hoặc cụm doanh nghiệp | Coi nhân viên cùng doanh nghiệp là độc lập hoàn toàn |
| Phân nhóm theo cửa hàng | Cửa hàng, có xét số khách trong cụm | Dùng công thức người dùng độc lập cho toàn bộ lượt mua |
| Một người xuất hiện trên nhiều thiết bị | Danh tính theo quy tắc đã xác định | Đếm trùng hoặc để một người nhận cả A lẫn B |

Cần luôn ghi rõ:

- `n` là cỡ mẫu **mỗi nhóm** hay **tổng hai nhóm**.
- Ai đủ điều kiện tham gia và khi nào được ghi nhận vào mẫu.
- Đơn vị nào được phân nhóm, đơn vị nào được phân tích.
- Khi nào kết quả của một người được xem là đã quan sát đầy đủ.

Trong thử nghiệm nhị phân đơn giản, khi các giả định khác không đổi, sai số chuẩn giảm xấp xỉ theo `1/√n`. Vì vậy, tăng mẫu gấp đôi không làm sai số giảm một nửa; muốn giảm khoảng một nửa thường cần mẫu gấp bốn.

**Mẫu lớn làm giảm bất định do lấy mẫu, không tự sửa được sai lệch.** Nếu sự kiện ghi nhận sai, hai nhóm bị lẫn trải nghiệm hoặc phân nhóm không ngẫu nhiên, thu thêm người dùng có thể chỉ làm kết quả sai trông chắc chắn hơn.

### Sơ đồ từ câu hỏi đến quyết định

```mermaid
flowchart TD
    A["Xác định quyết định sản phẩm và chỉ số chính"] --> B["Chốt quần thể, đơn vị phân nhóm và baseline"]
    B --> C["Chọn alpha, power và MDE; ước lượng mẫu"]
    C --> D{"Lưu lượng và thời gian có khả thi?"}
    D -->|Không| E["Sửa câu hỏi hoặc thiết kế trước khi chạy"]
    E --> B
    D -->|Có| F["Khóa kế hoạch phân tích và quy tắc dừng"]
    F --> G["Thu mẫu; kiểm tra dữ liệu; chờ đủ cửa sổ"]
    G --> H["Ước lượng hiệu ứng và khoảng tin cậy"]
    H --> I["Đối chiếu giá trị, chỉ số bảo vệ và quyết định"]
```

Nhánh quay lại diễn ra **trước thử nghiệm**. Khi đã xem kết quả, thay MDE hoặc quy tắc dừng để hợp thức hóa một người thắng sẽ làm mất ý nghĩa của kế hoạch ban đầu.

## 3. Mức ý nghĩa α: giới hạn cho sai lầm loại I

**Sai lầm loại I** là kết luận có tác động khi giả thuyết không có tác động thực sự đúng. Mức ý nghĩa `α` quy định tỷ lệ sai lầm loại I của quy trình kiểm định, xét qua nhiều lần lặp lại trong điều kiện các giả định được đáp ứng.

Với một kiểm định hai phía được thực hiện đúng một lần ở cuối thử nghiệm và `α = 0,05`, nếu hiệu ứng thật bằng 0 thì quy trình có xác suất khoảng 5% bác bỏ `H0` một cách sai lầm.

Điều này **không** có nghĩa:

- Kết luận thắng cụ thể có xác suất 95% là đúng.
- Giả thuyết không có tác động có xác suất 5% là đúng.
- Chỉ cần `p < 0,05` là thay đổi tạo đủ giá trị kinh doanh.

### p-value trả lời câu hỏi nào?

Trong ngữ cảnh này, p-value là xác suất, **giả sử H0 và mô hình phân tích đúng**, quan sát được thống kê kiểm định ít nhất cũng cực đoan như kết quả hiện có. Nó không phải xác suất `H0` đúng và không đo độ lớn tác động; xem các nguyên tắc diễn giải trong [tuyên bố của ASA về p-value](https://www.amstat.org/asa/files/pdfs/P-ValueStatement.pdf).

Ví dụ, nếu `p = 0,03` và ngưỡng đã định trước là `α = 0,05`, kết quả đạt ý nghĩa thống kê theo quy trình đó. Nếu nhóm thử nhiều biến thể, kiểm nhiều chỉ số hoặc xem kết quả để dừng tùy ý, ngưỡng 0,05 đơn lẻ không còn tự bảo đảm tỷ lệ sai lầm chung là 5%.

### Vì sao không luôn đặt α thật nhỏ?

Giảm `α` làm việc tuyên bố có tác động khó hơn. Nếu muốn giữ nguyên power và MDE, nhóm phải thu nhiều mẫu hơn. Nếu giữ nguyên cỡ mẫu, khả năng phát hiện một tác động thật sẽ giảm.

Sự lựa chọn phản ánh chi phí quyết định sai. Một thay đổi giá hoặc quy trình thanh toán có hậu quả khác một thay đổi bố cục ít rủi ro. Không có ngưỡng duy nhất thay thế được việc đánh giá hậu quả, nhưng ngưỡng phải được chọn trước khi xem kết quả.

### Một phía hay hai phía?

Kiểm định một phía hướng tăng xét một giả thuyết thay thế như `pB > pA`. Nó dành toàn bộ mức ý nghĩa cho một hướng và cần có lý do được xác định trước. Không được đổi từ hai phía sang một phía sau khi thấy kết quả gần đạt ngưỡng.

Việc chỉ mong B tốt hơn không tự động đủ để bỏ qua hướng suy giảm. Với nhiều thử nghiệm sản phẩm, kiểm định hai phía và theo dõi chỉ số bảo vệ là điểm khởi đầu dễ giải thích hơn. Nếu dùng kiểm định một phía, vẫn phải có cách phát hiện và xử lý tác hại phù hợp.

## 4. Statistical power: khả năng phát hiện một hiệu ứng cụ thể

**Sai lầm loại II** là không bác bỏ `H0` khi một hiệu ứng thuộc giả thuyết thay thế thực sự tồn tại. Ký hiệu xác suất này là `β`; **statistical power = 1 − β**.

Power phải gắn với **một độ lớn hiệu ứng giả định**, chứ không tồn tại độc lập với hiệu ứng:

> “Thiết kế có power 80% để phát hiện mức tăng từ 10% lên 12%, với kiểm định hai phía và α = 0,05.”

Câu này có nghĩa: nếu mức tăng thật đúng là 2 điểm phần trăm và các giả định phù hợp, lặp lại quy trình thử nghiệm nhiều lần sẽ có khoảng 80% lần bác bỏ `H0`.

Nó không có nghĩa:

- Có 80% xác suất B thực sự tốt hơn A.
- Hiệu ứng quan sát được sẽ bằng đúng 2 điểm phần trăm.
- Mọi tác động dương, dù nhỏ đến đâu, đều được phát hiện với xác suất 80%.

Một thiết kế có power 80% tại mức tăng 2 điểm phần trăm thường có power thấp hơn tại mức tăng 1 điểm phần trăm, và cao hơn tại mức tăng 3 điểm phần trăm. Có thể nghĩ về **đường cong power theo hiệu ứng**, thay vì một nhãn “thử nghiệm đủ mạnh” cho mọi câu hỏi.

### Những yếu tố làm power thay đổi

| Khi giữ các yếu tố còn lại không đổi | Hệ quả thường gặp |
|---|---|
| Tăng cỡ mẫu | Power tăng |
| Hiệu ứng thật lớn hơn | Dễ phát hiện hơn |
| Chỉ số biến động nhiều hơn | Khó phát hiện hơn |
| Giảm α | Power giảm |
| Phân bổ rất lệch giữa A và B | Thường cần tổng mẫu lớn hơn để đạt cùng power |
| Phân nhóm theo cụm có tương quan nội cụm | Ít thông tin độc lập hơn số bản ghi gợi ý |

Các mức 80% hoặc 90% thường được dùng để lập kế hoạch, nhưng không phải lựa chọn mặc định bất biến. Nếu bỏ lỡ một cải tiến có giá trị sẽ gây thiệt hại lớn, nhóm có thể cần power cao hơn và chấp nhận thời gian thử nghiệm dài hơn.

Không dùng “observed power” tính từ chính hiệu ứng ước lượng cuối cùng để diễn giải một kết quả không có ý nghĩa. Đại lượng đó không bổ sung bằng chứng độc lập đáng kể so với kết quả kiểm định; khoảng tin cậy giúp nhìn rõ hơn các hiệu ứng còn phù hợp với dữ liệu.

## 5. MDE: mức hiệu ứng dùng làm mục tiêu thiết kế

**Minimum detectable effect (MDE)** là độ lớn hiệu ứng mà thiết kế hướng đến phát hiện với power và mức ý nghĩa đã chọn. Trong bài này, MDE được biểu diễn bằng chênh lệch tuyệt đối giữa hai tỷ lệ.

Ví dụ:

```text
Baseline dự kiến:          10%
MDE tuyệt đối:              2 điểm phần trăm
Tỷ lệ B theo giả định:      12%
Power mục tiêu:             80%
Mức ý nghĩa:               5%, hai phía
```

Từ “minimum” dễ gây hiểu nhầm. MDE không phải một bức tường: tác động nhỏ hơn MDE vẫn có thể cho kết quả có ý nghĩa, còn tác động đúng bằng MDE vẫn có thể bị bỏ lỡ. MDE mô tả một điểm trên đường cong power, không bảo đảm kết quả từng lần chạy.

### MDE không đồng nhất với mức lợi ích tối thiểu đáng triển khai

Cần phân biệt ba khái niệm:

1. **Hiệu ứng tối thiểu có ý nghĩa kinh doanh:** mức tăng đủ bù chi phí, rủi ro, độ phức tạp và chi phí cơ hội.
2. **MDE của thiết kế:** mức tăng mà thử nghiệm đủ khả năng phát hiện theo power đã chọn.
3. **Hiệu ứng kỳ vọng:** dự đoán tác động thực tế dựa trên nghiên cứu, cơ chế tác động hoặc các thử nghiệm trước.

Chúng có thể trùng nhau nhưng không tự động là một. Ví dụ, mức tăng 0,5 điểm phần trăm đã đáng triển khai, nhưng với lưu lượng hiện có, nhóm chỉ đủ nguồn lực thiết kế MDE 2 điểm phần trăm. Thử nghiệm đó có thể bỏ lỡ những cải tiến nhỏ mà vẫn đáng làm.

Ngược lại, chọn MDE 0,1 điểm phần trăm có thể khiến thử nghiệm rất dài dù thay đổi nhỏ như vậy không ảnh hưởng đến quyết định. Độ nhạy cao chỉ hữu ích khi nó phục vụ lựa chọn thực tế.

### Chọn MDE từ giá trị, không từ mong muốn có kết quả sớm

Một cách làm thực tế:

- Ước lượng mức thay đổi chỉ số sẽ làm quyết định ra mắt khác đi.
- Chuyển mức đó sang đơn vị tuyệt đối của chỉ số chính.
- So sánh với phạm vi hiệu ứng có cơ sở kỳ vọng.
- Tính mẫu và thời gian cần thiết.
- Nếu không khả thi, thay đổi câu hỏi, thiết kế hoặc kế hoạch, thay vì tự nhận một thử nghiệm yếu là đủ sức kết luận.

Với sản phẩm có 100.000 người dùng mới đủ điều kiện mỗi tháng, tăng 1 điểm phần trăm tỷ lệ kích hoạt tương ứng khoảng 1.000 lượt kích hoạt bổ sung mỗi tháng **nếu hiệu ứng duy trì khi triển khai trên cùng quần thể**. Đây là phép ngoại suy minh họa, chưa phải dự báo doanh thu: kích hoạt thêm có thể không chuyển thành người dùng trả phí hoặc giá trị giữ chân tương ứng.

## 6. Tính cỡ mẫu cho hai tỷ lệ: hiểu công thức và giả định

Với hai nhóm độc lập, phân bổ đều, chỉ số nhị phân, kiểm định hai phía và xấp xỉ chuẩn, có thể ước lượng cỡ mẫu mỗi nhóm bằng:

```text
n ≈ 2 × (z(1−α/2) + z(1−β))² × p̄ × (1−p̄) / δ²

Trong đó:
  p0 = tỷ lệ dự kiến của nhóm A
  p1 = tỷ lệ dự kiến của nhóm B theo hiệu ứng muốn phát hiện
  p̄  = (p0 + p1) / 2
  δ  = |p1 − p0|, ở dạng tỷ lệ thập phân
  n  = số người dùng mỗi nhóm, không phải tổng hai nhóm
```

Các hệ số xấp xỉ thường dùng:

| Lựa chọn | Hệ số z |
|---|---:|
| α = 0,05, hai phía | 1,96 |
| Power = 80% | 0,842 |
| Power = 90% | 1,282 |

Một xấp xỉ chi tiết hơn tách phần biến động dưới giả thuyết không và giả thuyết thay thế:

```text
n ≈ [z(1−α/2) × √(2p̄(1−p̄))
     + z(1−β) × √(p0(1−p0) + p1(1−p1))]² / (p1−p0)²
```

Hai công thức có thể cho số hơi khác. Công cụ tính mẫu còn có thể dùng kiểm định khác, hiệu chỉnh liên tục hoặc phương pháp chính xác. Phải đối chiếu thiết kế và phương pháp phân tích, không chỉ chép kết quả từ công cụ bất kỳ.

### Ví dụ tính từng bước

Dùng baseline 10%, mục tiêu phát hiện 12%, α = 0,05 hai phía và power 80%:

```text
p0 = 0,10
p1 = 0,12
p̄  = 0,11
δ  = 0,02

n ≈ 2 × (1,959964 + 0,841621)² × 0,11 × 0,89 / 0,02²
  ≈ 3.842,03 → làm tròn lên 3.843 người mỗi nhóm

Tổng mẫu tối thiểu theo xấp xỉ này ≈ 7.686 người
```

Dòng tính dùng hệ số z nhiều chữ số để kết quả làm tròn nhất quán; nếu thế các hệ số đã rút gọn trong bảng, kết quả làm tròn có thể lệch một người. Công thức tách hai thành phần ở trên cho khoảng 3.841 người mỗi nhóm. Trong lập kế hoạch minh họa, nhóm có thể chọn **4.000 người mỗi nhóm, tổng 8.000**, rồi kiểm tra lại bằng phương pháp dự kiến sử dụng thực tế. Có thể tra cách phân biệt phương sai dưới H0 và H1 trong [tài liệu power cho hai tỷ lệ của statsmodels](https://www.statsmodels.org/stable/generated/statsmodels.stats.proportion.power_proportions_2indep.html).

Làm tròn lên không phải giấy phép bỏ qua sai số thiết kế. Cần xác nhận baseline được lấy từ cùng quần thể đủ điều kiện và cùng định nghĩa chỉ số; nếu lấy tỷ lệ của toàn bộ người dùng cũ để tính thử nghiệm người dùng mới, đầu vào có thể không phù hợp.

### Nếu muốn phát hiện thay đổi nhỏ hơn thì sao?

Từ công thức có quan hệ gần đúng:

```text
n tỷ lệ nghịch với δ²
```

Nếu giữ độ biến động gần như không đổi, giảm MDE một nửa làm cỡ mẫu tăng khoảng bốn lần. Với baseline 10%, chuyển mục tiêu từ 12% xuống 11% theo công thức đơn giản cho khoảng **14.752 người mỗi nhóm**. Con số không đúng bằng bốn lần vì `p̄` cũng thay đổi.

Nếu giữ mục tiêu 10% → 12% nhưng nâng power từ 80% lên 90%, cỡ mẫu theo công thức đơn giản tăng lên khoảng **5.144 người mỗi nhóm**. Nhóm phải chọn sự đánh đổi giữa tốc độ ra quyết định và nguy cơ bỏ lỡ tác động thật.

### Khi lưu lượng cố định, có thể giải ngược MDE

Nếu chỉ có một lượng mẫu và thời gian nhất định, có thể hỏi:

> “Với mẫu này, chúng ta đủ power để phát hiện mức thay đổi khoảng bao nhiêu?”

Khi giữ xấp xỉ độ biến động không đổi, MDE tỷ lệ nghịch với căn bậc hai của cỡ mẫu. Nếu chỉ thu được khoảng một nửa số mẫu mỗi nhóm của thiết kế MDE 2 điểm phần trăm, MDE khả thi tăng lên gần `2 × √2 ≈ 2,83` điểm phần trăm.

Đây là xấp xỉ để trao đổi về khả thi. Khi chốt thiết kế, cần giải lại với baseline, tỷ lệ giả định và phương pháp kiểm định tương ứng.

## 7. Từ cỡ mẫu sang thời gian thử nghiệm

Công thức sơ bộ:

```text
Số ngày tiếp nhận mẫu
≈ tổng số người cần phân nhóm / số người mới đủ điều kiện mỗi ngày
```

Giả sử cần 8.000 người, có 1.000 người mới đủ điều kiện mỗi ngày và toàn bộ họ được đưa vào A/B 1:1. Số ngày tiếp nhận danh nghĩa là khoảng 8 ngày.

Tuy nhiên, ngày có đủ lượt phân nhóm chưa chắc là ngày có đủ dữ liệu:

1. Nếu chỉ số có cửa sổ 7 ngày, cần chờ nhóm người vào cuối cùng hoàn tất cửa sổ đó.
2. Nếu hành vi khác nhau theo ngày trong tuần, kế hoạch nên bao phủ chu kỳ có liên quan thay vì chỉ chạy vài ngày thuận lợi.
3. Nếu chỉ 50% lưu lượng đủ điều kiện được đưa vào thử nghiệm, thời gian tiếp nhận mẫu xấp xỉ tăng gấp đôi.
4. Nếu một người quay lại nhiều ngày, không được tính họ như người mới mỗi ngày.
5. Nếu dữ liệu có độ trễ xử lý, cần cộng thời gian đối soát và hoàn thiện dữ liệu.

Trong ví dụ này, nhóm có thể **định trước** một đợt tiếp nhận 14 ngày để phủ hai chu kỳ tuần, với điều kiện đạt ít nhất 4.000 người mỗi nhóm. Ở lưu lượng dự kiến, đợt đó tạo khoảng 7.000 người mỗi nhóm, vượt mức tối thiểu. Sau đó chờ thêm 7 ngày cho cohort cuối trưởng thành; mốc đọc kết quả đầy đủ sớm nhất vào khoảng ngày 21, chưa tính độ trễ dữ liệu.

Nếu lưu lượng thực tế thấp hơn dự kiến và đến ngày 14 chưa đủ mẫu, làm theo quy tắc đã chốt về kéo dài hay kết thúc với kết quả chưa đủ thông tin. Không lựa chọn thời điểm kết thúc dựa vào việc p-value vừa trở nên thuận lợi.

Khoảng 14 ngày không phải quy tắc phổ quát: một sản phẩm có chu kỳ sử dụng theo tháng có thể cần kế hoạch khác. Cỡ mẫu và độ bao phủ thời gian giải quyết hai vấn đề khác nhau, không thay thế nhau.

## 8. Đọc kết quả bằng độ lớn hiệu ứng và khoảng tin cậy

Xét một bộ kết quả minh họa riêng với 4.000 người mỗi nhóm và tất cả đã có đủ 7 ngày quan sát:

| Nhóm | Người đã phân nhóm | Người kích hoạt | Tỷ lệ |
|---|---:|---:|---:|
| A | 4.000 | 400 | 10% |
| B | 4.000 | 480 | 12% |

Ước lượng chênh lệch là `+2 điểm phần trăm`. Sai số chuẩn xấp xỉ cho chênh lệch hai tỷ lệ:

```text
SE ≈ √[p̂A(1−p̂A)/nA + p̂B(1−p̂B)/nB]
   ≈ √[0,10×0,90/4.000 + 0,12×0,88/4.000]
   ≈ 0,00699

Khoảng tin cậy 95% xấp xỉ:
  0,02 ± 1,96 × 0,00699
  ≈ [0,0063; 0,0337]
  ≈ [+0,63; +3,37] điểm phần trăm
```

Khoảng này nằm trên 0, cho thấy bằng chứng về tác động dương theo cách phân tích xấp xỉ đang dùng. Nhưng nếu doanh nghiệp cần **chứng minh lợi ích vượt 1 điểm phần trăm**, khoảng trên vẫn chứa những giá trị thấp hơn 1 điểm phần trăm. Có ý nghĩa thống kê so với 0 không đồng nghĩa đã chứng minh vượt ngưỡng kinh doanh đó.

Khoảng tin cậy 95% được hiểu qua tính chất của quy trình: lặp lại lấy mẫu và dựng khoảng theo cùng cách, khoảng 95% số khoảng sẽ bao phủ tham số thật khi các giả định đúng. Không diễn giải trực tiếp là tham số cố định có xác suất 95% nằm trong khoảng đã tính.

Công thức khoảng ở trên dùng xấp xỉ chuẩn để minh họa. Với mẫu nhỏ, sự kiện hiếm hoặc tỷ lệ gần 0 hay 1, cần phương pháp khoảng và kiểm định phù hợp hơn. Không dùng công thức này một cách máy móc cho mọi chỉ số.

### Ba tình huống dễ bị đánh đồng

| Khoảng hiệu ứng minh họa | Có thể nói gì? | Không được suy ra |
|---|---|---|
| `[+0,6; +3,4]` điểm phần trăm | Có bằng chứng tăng so với 0; độ lớn vẫn còn bất định | Chắc chắn tăng ít nhất 2 điểm phần trăm |
| `[−0,2; +0,3]` điểm phần trăm | Ước lượng khá hẹp quanh 0; các tác động lớn ngoài khoảng ít phù hợp hơn theo mô hình | Hai phiên bản giống hệt nhau |
| `[−2,0; +3,0]` điểm phần trăm | Kết quả chưa phân biệt được cả tác hại lẫn lợi ích đáng kể | B không có tác động |

Muốn tuyên bố tương đương hoặc không thua kém phải định trước biên chấp nhận và thiết kế kiểm định tương ứng. “Không có ý nghĩa thống kê” không phải một kiểm định tương đương thành công.

## 9. Những tình huống làm phép tính đơn giản không còn đủ

### 9.1. Xem p-value liên tục rồi dừng khi thắng

Tính mẫu cố định và kiểm định một lần ở cuối không cho phép tùy ý kiểm tra mỗi ngày rồi dừng khi `p < 0,05`. Cách làm đó làm thay đổi tính chất sai lầm loại I.

Có thể theo dõi chất lượng dữ liệu, phân bổ nhóm và chỉ số an toàn theo quy tắc đã định trước. Nếu cần quyết định sớm dựa trên hiệu quả, hãy thiết kế kiểm định tuần tự hoặc phương pháp hỗ trợ theo dõi liên tục phù hợp ngay từ đầu, cùng người phụ trách thống kê. Không gắn nhãn “sequential” sau khi đã dừng tùy hứng.

### 9.2. Nhiều biến thể, nhiều chỉ số, nhiều phân khúc

Nếu thử nhiều giả thuyết rồi chỉ báo cáo kết quả có p-value nhỏ nhất, xác suất tìm thấy một “người thắng” ngẫu nhiên tăng lên. Ví dụ, với 20 kiểm định độc lập và mỗi kiểm định có α = 0,05, xác suất có ít nhất một kết quả dương tính giả khi tất cả H0 đều đúng là:

```text
1 − (1 − 0,05)^20 ≈ 64%
```

Giả định độc lập không luôn đúng trong dữ liệu sản phẩm, nhưng ví dụ cho thấy vì sao không thể coi mỗi ngưỡng 5% là bảo đảm cho toàn bộ quyết định. Cần định trước họ giả thuyết, chỉ số chính, cách xử lý nhiều so sánh và phân biệt phân tích xác nhận với khám phá. Điều chỉnh mức ý nghĩa có thể làm tăng mẫu cần thiết.

### 9.3. Chỉ số liên tục hoặc phân phối lệch

Doanh thu mỗi người dùng, số phút sử dụng hoặc số đơn hàng không phải chỉ số nhị phân. Cỡ mẫu phụ thuộc vào phương sai và phương pháp ước lượng tương ứng; không đưa các chỉ số đó vào công thức tỷ lệ.

Với doanh thu có nhiều số 0 và một số giao dịch rất lớn, trung bình có thể biến động mạnh. Cần dữ liệu lịch sử phù hợp và thiết kế phân tích trước, thay vì loại các giá trị bất lợi sau khi nhìn kết quả. Mô phỏng theo thiết kế thực tế có thể hữu ích khi xấp xỉ đơn giản không đáng tin cậy.

### 9.4. Tương quan theo cụm và ảnh hưởng chéo

Những người trong cùng nhóm làm việc có thể ảnh hưởng lẫn nhau. Nếu A và B chia sẻ nội dung hoặc người quản trị áp dụng cùng một thay đổi cho cả tổ chức, giả định các đơn vị độc lập có thể bị vi phạm.

Với mô hình cụm đơn giản có kích thước cụm bằng nhau, một hệ số phóng đại phương sai thường dùng để hình dung là:

```text
Design effect ≈ 1 + (m − 1) × ρ

m: số quan sát trung bình trong một cụm
ρ: tương quan nội cụm
```

Đây không phải công thức hoàn chỉnh cho mọi thử nghiệm theo cụm. Số cụm, kích thước cụm không đều và cách phân nhóm đều quan trọng. Có hàng nghìn người trong vài doanh nghiệp không đồng nghĩa có hàng nghìn đơn vị độc lập để kiểm định.

### 9.5. Tỷ lệ phân nhóm bất thường hoặc dữ liệu bị thiếu

Nếu thiết kế 1:1 nhưng số người quan sát lệch bất thường, cần điều tra sample ratio mismatch, tức sai lệch tỷ lệ mẫu so với phân bổ dự kiến. Nguyên nhân có thể nằm ở phân nhóm, điều kiện đủ tiêu chuẩn hoặc luồng ghi nhận.

Không tự xóa bớt người để ép hai nhóm bằng nhau. Không tự cộng một tỷ lệ dự phòng vào mẫu rồi coi dữ liệu thiếu đã được xử lý. Với chỉ số nhị phân, “không kích hoạt sau đủ cửa sổ” có thể hợp lệ là 0; “không biết do mất log” là vấn đề đo lường khác. Hai tình huống không được đánh đồng.

## 10. Quy trình lập kế hoạch có thể dùng trong công việc

Trước khi đưa thử nghiệm vào lộ trình, PM nên cùng người phụ trách dữ liệu hoàn thành một bản thiết kế ngắn:

```text
Câu hỏi quyết định:
  Có triển khai hướng dẫn bằng ghi chú mẫu cho người dùng mới không?

Cơ chế giả thuyết:
  Ghi chú mẫu giúp hiểu cách dùng và giảm bước bắt đầu.

Quần thể và phân nhóm:
  Người dùng mới đủ điều kiện; phân nhóm theo người dùng, 1:1.

Chỉ số chính và cửa sổ:
  Tỷ lệ tạo và lưu ghi chú đầu tiên trong 7 ngày sau phân nhóm.

Baseline và nguồn ước lượng:
  10%; cần xác nhận từ dữ liệu cùng quần thể, cùng định nghĩa.

Ngưỡng giá trị kinh doanh:
  Ghi riêng mức tăng tối thiểu đáng triển khai và lý do.

Thiết kế thống kê minh họa:
  Hai phía; α = 0,05; power = 80%; MDE = 2 điểm phần trăm.
  Tối thiểu khoảng 3.843 mỗi nhóm; kế hoạch làm tròn 4.000.

Kế hoạch thời gian:
  Định trước thời gian tiếp nhận, mức mẫu tối thiểu,
  thời gian chờ cửa sổ 7 ngày và cách xử lý thiếu lưu lượng.

Chỉ số bảo vệ:
  Ví dụ tỷ lệ lỗi và tỷ lệ xóa ghi chú ngay sau khi tạo;
  cần chốt giới hạn chấp nhận trước khi chạy.

Phân tích và dừng:
  Định trước phương pháp, cách xử lý nhiều kiểm định,
  phân tích khám phá và quy tắc dừng an toàn.

Quyết định:
  Xem độ lớn hiệu ứng, khoảng bất định, ngưỡng giá trị,
  chỉ số bảo vệ và chi phí vận hành, không chỉ p-value.
```

Nếu cỡ mẫu đòi hỏi nhiều tháng nhưng sản phẩm thay đổi hàng tuần, đó là một phát hiện quan trọng về khả thi, không phải lỗi của phép tính. Nhóm có thể chọn biến thể có cơ chế tác động mạnh hơn, giảm số nhánh, cải thiện độ chính xác đo lường hoặc dùng nghiên cứu định tính để loại giả thuyết yếu trước. Không được thay chỉ số bằng một chỉ số dễ đạt hơn mà chưa chứng minh nó phù hợp với quyết định sản phẩm.

## Sản phẩm mẫu: hồ sơ quyết định cho thử nghiệm hướng dẫn ghi chú

### Bối cảnh và bản thiết kế đã chốt

Đây là **tình huống giả định hoàn chỉnh**, không phải kết quả của một doanh nghiệp thực. Ứng dụng ở mục 1 có 1.000 người dùng mới đủ điều kiện mỗi ngày. Dữ liệu lịch sử cùng định nghĩa chỉ số cho baseline 10%. PM muốn quyết định có đưa hướng dẫn bằng ghi chú mẫu vào sản phẩm hay không; nhóm chấp nhận một quy tắc kinh doanh dùng cả ước lượng điểm và bất định, không yêu cầu chứng minh lợi ích chắc chắn vượt 1 điểm phần trăm.

**Đầu ra 1: bản kế hoạch có thể bàn giao cho nhóm dữ liệu và kỹ thuật.**

| Thành phần | Nội dung đã điền |
|---|---|
| Giả thuyết và biến thể | Ghi chú mẫu giảm trở ngại bắt đầu; A giữ hướng dẫn hiện tại, B dùng ghi chú mẫu |
| Quần thể và mẫu số | Người mới, không phải tài khoản thử nghiệm nội bộ; xác định đủ điều kiện trước phân nhóm; giữ toàn bộ người đã phân nhóm trong mẫu số |
| Đơn vị và tỷ lệ | Một `user_id` ổn định là một đơn vị; phân ngẫu nhiên 1:1; không đổi nhóm khi quay lại |
| Chỉ số chính | Có ít nhất một sự kiện lưu ghi chú thành công trong 7 × 24 giờ kể từ lúc phân nhóm; sự kiện trùng không làm tăng tử số |
| Thông số thiết kế | Baseline 10%; MDE 2 điểm phần trăm; α = 0,05 hai phía; power 80%; tối thiểu 4.000 người mỗi nhóm sau làm tròn kế hoạch |
| Thời gian và tập phân tích | Nhận tất cả người đủ điều kiện trong 14 ngày, không cắt ở người thứ 8.000; chờ thêm 7 ngày và xác nhận dữ liệu hoàn thiện; phân tích một lần ở cuối |
| Chỉ số bảo vệ | Tỷ lệ người gặp ít nhất một lỗi lưu trong cùng cửa sổ; yêu cầu cận trên khoảng tin cậy 95% của mức tăng lỗi nhỏ hơn +0,5 điểm phần trăm; sự cố nghiêm trọng đã xác minh thì dừng an toàn ngay |
| Quy tắc giá trị | Chỉ cân nhắc ra mắt nếu dữ liệu hợp lệ, đủ mẫu và thời gian; khoảng tin cậy 95% của hiệu ứng chính có cận dưới > 0; ước lượng điểm ≥ +1 điểm phần trăm; chỉ số bảo vệ đạt |
| Ngoại lệ đã định trước | Hết ngày 14 chưa đủ mẫu thì không kéo dài vì kết quả đang thuận lợi; báo chưa đạt thiết kế. Phân bổ bất thường hoặc mất log thì chặn kết luận hiệu quả và điều tra |
| Trách nhiệm | PM giữ câu hỏi và quy tắc quyết định; nhóm dữ liệu khóa phương pháp, kiểm tra phân bổ và tính khoảng; kỹ thuật giữ gán nhóm, đối soát sự kiện và khả năng quay về A |

Giới hạn +0,5 điểm phần trăm của lỗi và ngưỡng giá trị +1 điểm phần trăm là lựa chọn riêng của ca giả định, không phải chuẩn áp dụng cho mọi sản phẩm. Với ca này, nhóm dữ liệu đã chốt dùng xấp xỉ chuẩn cho chênh lệch hai tỷ lệ vì số sự kiện đủ lớn; chỉ có một so sánh xác nhận cho chỉ số chính. Các phân khúc còn lại chỉ dùng để khám phá, không tự tạo thêm kết luận thắng.

### Kết quả, bảng quyết định và biên bản kết luận

Đến mốc đọc kết quả, giả định đã đối soát thành công việc gán nhóm, log và cửa sổ quan sát; không có sự cố nghiêm trọng. Khác với bộ dữ liệu minh họa riêng ở mục 8, đây là kết quả của **toàn bộ đợt 14 ngày**, không phải dừng sớm ở 4.000 người mỗi nhóm:

| Chỉ số | A: 7.000 người | B: 7.000 người | B trừ A và khoảng tin cậy 95% xấp xỉ |
|---|---:|---:|---|
| Kích hoạt | 700, tức 10% | 840, tức 12% | +2 điểm phần trăm; khoảng [+0,96; +3,04] điểm phần trăm |
| Có lỗi lưu | 70, tức 1% | 77, tức 1,1% | +0,1 điểm phần trăm; khoảng [−0,24; +0,44] điểm phần trăm |

Áp dụng công thức sai số chuẩn ở mục 8 cho từng chỉ số. Các khoảng riêng lẻ không phải bảo đảm đồng thời 95% cho mọi chỉ số và mọi phân khúc; không mở rộng kết luận ra những so sánh chưa được thiết kế.

**Đầu ra 2: bảng quy tắc quyết định đã điền.** Áp dụng từ trên xuống để không bỏ qua cổng an toàn hoặc tính hợp lệ.

| Ưu tiên | Điều kiện | Hành động và câu được phép báo cáo |
|---|---|---|
| 1 | Sự cố nghiêm trọng hoặc chỉ số bảo vệ không đạt | Không ra mắt; xử lý an toàn trước, dù chỉ số kích hoạt có vẻ tốt |
| 2 | Log, gán nhóm hoặc phân bổ chưa được xác nhận hợp lệ | Chặn kết luận nhân quả; ghi rõ vấn đề dữ liệu và người phụ trách điều tra |
| 3 | Dữ liệu hợp lệ nhưng thiếu mẫu hoặc chưa đủ cửa sổ | Chưa đủ thông tin theo thiết kế; không đổi α hay MDE để gọi là thắng |
| 4 | Các cổng trên đạt; cận dưới hiệu ứng chính > 0 và ước lượng điểm ≥ +1 điểm phần trăm | Cho phép ra mắt có giám sát theo quy tắc đã chốt, kèm khoảng bất định |
| 5 | Các cổng trên đạt nhưng điều kiện hiệu quả không đạt | Không ra mắt dựa trên thử nghiệm này; nêu khoảng hiệu ứng còn phù hợp và xem lại giả thuyết |

**Đầu ra 3: biên bản quyết định hoàn chỉnh.** “Ra mắt có giám sát biến thể B. Cả hai nhóm có 7.000 người và đủ 7 ngày quan sát; mức tăng kích hoạt ước lượng là +2 điểm phần trăm, khoảng tin cậy 95% xấp xỉ [+0,96; +3,04]. Cận trên mức tăng lỗi là +0,44 điểm phần trăm, dưới giới hạn +0,5 đã chốt. Kết quả đạt quy tắc ra mắt của ca này, nhưng chưa chứng minh lợi ích vượt +1 điểm phần trăm vì cận dưới vẫn thấp hơn ngưỡng đó. PM và kỹ thuật tiếp tục theo dõi lỗi trong quá trình triển khai; kết quả A/B không bảo đảm hiệu ứng sẽ giữ nguyên ở quần thể khác.”

### Vì sao chọn thiết kế này và xử lý ngoại lệ ra sao?

1. **Phân nhóm theo người thay vì phiên:** một người có nhiều lần mở ứng dụng vẫn chỉ đóng góp một đơn vị, tránh phóng đại thông tin độc lập và lẫn A/B.
2. **Giữ đợt nhận mẫu 14 ngày cùng cửa sổ 7 ngày:** bao phủ hai chu kỳ tuần liên quan đến hành vi ứng dụng; đủ 8.000 người sớm hơn không cho phép rút ngắn kế hoạch sau khi nhìn kết quả.
3. **Tách MDE 2 điểm phần trăm với ngưỡng ra mắt 1 điểm phần trăm:** nhóm biết thiết kế có thể bỏ lỡ tác động nhỏ vẫn đáng làm. Quy tắc chấp nhận điểm ước lượng từ 1 trở lên là quyết định chịu rủi ro, không phải tuyên bố thống kê rằng hiệu ứng thật luôn vượt 1.
4. **Đặt cổng bảo vệ trước lợi ích:** kích hoạt tăng có thể đi kèm ghi chú lưu lỗi. Kiểm tra riêng rủi ro này tránh ra mắt một cải tiến chỉ đẹp trên chỉ số chính.

**Nhánh ngoại lệ:** nếu cuối ngày 14 chỉ đạt 3.000 người mỗi nhóm, nhóm vẫn chờ cohort cuối đủ cửa sổ nhưng ghi “không đạt mẫu kế hoạch”; không gọi p-value thuận lợi là đạt thiết kế. Nếu phát hiện log bị mất chỉ ở B, cả việc tăng mẫu lẫn gán mọi trường hợp mất log thành “không kích hoạt” đều không khôi phục so sánh hợp lệ. Nhóm điều tra khả năng phục hồi dữ liệu, ghi tác động lên thiết kế và chỉ lên kế hoạch chạy lại sau khi xác nhận cách đo đúng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Ghi “tăng 2%” cho thay đổi 10% → 12% | Trộn mức tuyệt đối và tương đối, khiến tính mẫu dùng sai hiệu ứng | Sai: nhập δ = 0,2. Đúng: ghi +2 điểm phần trăm, +20% tương đối; nhập δ = 0,02 |
| Lấy 8.000 phiên của 2.000 người làm 8.000 mẫu độc lập | Nhầm đơn vị quan sát; sai số bị đánh giá thấp | Đếm người duy nhất theo đơn vị phân nhóm, mỗi người một kết quả trong cửa sổ đã định |
| Công cụ trả 4.000 mỗi nhóm nhưng chỉ thu 4.000 tổng | Không đọc phạm vi của `n`, làm thiếu khoảng một nửa mẫu | Ghi rõ `nA = 4.000`, `nB = 4.000`, tổng 8.000 ngay trong kế hoạch |
| Nói α = 5% nghĩa là B có 95% khả năng tốt hơn | Đảo xác suất có điều kiện; gây tự tin sai vào quyết định ra mắt | Mô tả α là tỷ lệ dương tính giả của quy trình khi H0 đúng; báo hiệu ứng và khoảng tin cậy riêng |
| Chọn MDE thật lớn chỉ để công cụ cho thời gian ngắn | MDE rời câu hỏi kinh doanh, có thể bỏ lỡ cải tiến nhỏ đáng giá | Ghi cả ngưỡng giá trị lẫn MDE; nếu lưu lượng không đủ, báo giới hạn và sửa thiết kế trước khi chạy |
| Dừng ở ngày có `p < 0,05` hoặc chọn một phân khúc thắng | Chọn lọc thời điểm hoặc giả thuyết sau khi nhìn dữ liệu làm tăng dương tính giả | Với thiết kế mẫu cố định, đọc hiệu quả một lần theo kế hoạch; nếu cần theo dõi hiệu quả liên tục, chọn phương pháp tuần tự từ đầu |
| Đủ mẫu đã gán nhóm là công bố ngay | Người vào cuối chưa có đủ 7 ngày, làm chỉ số chưa trưởng thành | Khóa cửa sổ cho từng người; chờ cohort cuối và độ trễ đối soát trước phân tích cuối |
| Báo “không khác biệt” khi khoảng còn rất rộng qua 0 | Nhầm không bác bỏ H0 với chứng minh tương đương | Ghi “chưa phân biệt được các tác động trong khoảng”; nếu cần tương đương, định biên và thiết kế tương ứng trước |

## Bài thực hành

Các ca dưới đây độc lập với nhau và với sản phẩm mẫu. Dữ kiện đều giả định; dùng đúng đơn vị người dùng, không cộng mẫu giữa các bài.

### Bài 1. Chuyển đơn vị và tính cỡ mẫu

Một luồng đăng ký có baseline 20%, muốn phát hiện tỷ lệ 23%; kiểm định hai phía α = 0,05, power 80%, hai nhóm độc lập phân bổ đều. Dùng công thức đơn giản ở mục 6 với `z = 1,96` và `0,842`, không hiệu chỉnh liên tục.

**Đầu ra:** một bảng ghi MDE tuyệt đối, MDE tương đối, δ đưa vào công thức, cỡ mẫu mỗi nhóm làm tròn lên và tổng mẫu. Giải thích vì sao không điền `3` vào vị trí δ.

### Bài 2. Lập lịch khi chỉ dùng một phần lưu lượng

Thiết kế khác cần 6.000 người mỗi nhóm. Có 1.200 người mới đủ điều kiện mỗi ngày, chỉ 50% được đưa vào thử nghiệm và chia A/B 1:1. Lưu lượng đều, không trùng người; cửa sổ chỉ số là 7 ngày, độ trễ hoàn thiện dữ liệu là 1 ngày. Kế hoạch yêu cầu ít nhất 14 ngày tiếp nhận và không dừng theo hiệu quả.

**Đầu ra:** tính lưu lượng vào mỗi nhóm mỗi ngày, thời gian tiếp nhận để đồng thời đạt mẫu và thời gian tối thiểu, mốc đọc dữ liệu đầy đủ tính từ lúc bắt đầu. Nêu vì sao ngày đạt tổng 12.000 không nhất thiết là ngày kết luận.

### Bài 3. Chặn kết luận khi đơn vị và phân bổ có vấn đề

Một kế hoạch phân ngẫu nhiên 1:1 cần ít nhất 4.000 người mỗi nhóm, nhận mẫu cố định 14 ngày và không kéo dài. Sau khi cửa sổ đã hoàn tất, bảng điều khiển ghi 4.500 phiên ở A và 4.500 phiên ở B; đối soát theo danh tính chỉ có 2.700 người A và 3.300 người B. Chưa xác nhận vì sao số người lệch. Đồng nghiệp đề nghị xóa 600 người B để “cân mẫu”, rồi công bố kết quả thắng dựa trên số phiên.

**Đầu ra:** viết phản hồi tối đa 5 câu, gồm cỡ mẫu đúng theo người, hai lý do chưa được tuyên bố thắng, cách xử lý lệch nhóm và lý do không xóa người B. Không cần tính lại p-value từ số phiên.

### Bài 4. Thiết kế quyết định trong giới hạn thời gian

Một sản phẩm có baseline 8%, MDE đã chọn là +1 điểm phần trăm; phương pháp dự kiến đã được người phụ trách dữ liệu kiểm tra và nhóm làm tròn kế hoạch lên 12.300 người mỗi nhóm, α = 0,05 hai phía, power 80%. Có 800 người mới đủ điều kiện mỗi ngày, lưu lượng đều. Hạn 42 ngày bao gồm 7 ngày chờ cửa sổ, không có độ trễ xử lý; thời gian tiếp nhận phải là số tuần trọn vẹn. Hạ tầng cho phép dùng tối đa 100% lưu lượng đủ điều kiện một cách an toàn, nhưng đề xuất ban đầu chỉ dùng 50%. Ngưỡng kinh doanh do PM chọn là +0,5 điểm phần trăm; chỉ số bảo vệ yêu cầu cận trên khoảng tin cậy 95% của mức tăng lỗi < +0,3 điểm phần trăm.

**Đầu ra:** chọn tỷ lệ lưu lượng và lịch tiếp nhận khả thi; chỉ ra vì sao đề xuất 50% không đạt. Viết một bản thiết kế sáu trường: quần thể/phân nhóm, chỉ số/cửa sổ, α–power–MDE–mẫu, lịch, quy tắc ra mắt, ngoại lệ. Quy tắc ra mắt dùng ước lượng điểm ≥ ngưỡng kinh doanh, cận dưới khoảng hiệu ứng chính > 0 và chỉ số bảo vệ đạt; phải nói rõ không bảo đảm hiệu ứng thật vượt ngưỡng kinh doanh.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** MDE tuyệt đối = 3 điểm phần trăm; tương đối = `3/20 = 15%`; δ = 0,03; `p̄ = 0,215`. Cỡ mẫu `n ≈ 2 × (1,96 + 0,842)² × 0,215 × 0,785 / 0,03² ≈ 2.944,64`, làm tròn lên **2.945 người mỗi nhóm**, tổng **5.890**. Không nhập 3 vì công thức dùng tỷ lệ thập phân; sai đơn vị bị bình phương ở mẫu số nên phá hỏng kết quả.
2. **Bài 2:** Toàn thử nghiệm nhận `1.200 × 50% = 600` người/ngày, mỗi nhóm 300. Cần `6.000/300 = 20` ngày tiếp nhận, lớn hơn mức tối thiểu 14 ngày. Mốc đọc đầy đủ xấp xỉ **20 + 7 + 1 = 28 ngày** sau bắt đầu. Đủ 12.000 người phân nhóm mới chỉ hoàn thành tiếp nhận; kết quả người vào cuối chưa trưởng thành trước khi hết cửa sổ và độ trễ.
3. **Bài 3:** Có 2.700 người A và 3.300 người B, chưa nhóm nào đạt 4.000; 4.500 phiên không thay thế số người độc lập. Phân bổ theo người lệch so với 1:1 và chưa rõ nguyên nhân, nên không coi bảng phiên cân bằng là bằng chứng thiết kế hợp lệ. Giữ nguyên người và lịch sử gán nhóm, kiểm tra điều kiện đủ tiêu chuẩn, gán nhóm, danh tính và log để điều tra SRM. Không xóa 600 người B vì chọn lọc hậu nghiệm không sửa nguyên nhân và có thể tạo sai lệch. Theo quy tắc không kéo dài, báo không đạt thiết kế, xử lý nguyên nhân trước khi cân nhắc thử nghiệm mới.
4. **Bài 4:** Chọn **100% lưu lượng**, phân 1:1 và nhận cố định **35 ngày**, chờ 7 ngày để đọc ở ngày **42**. Khi dùng 50%, chỉ có `800 × 0,5 × 35 / 2 = 7.000` người mỗi nhóm, thiếu so với 12.300; ở 100% dự kiến 14.000 mỗi nhóm. Bản thiết kế sáu trường có thể là:
   - **Quần thể/phân nhóm:** người mới đủ điều kiện xác định trước; đơn vị người dùng ổn định; phân ngẫu nhiên A/B 1:1 trên toàn bộ lưu lượng đó.
   - **Chỉ số/cửa sổ:** tỷ lệ kích hoạt trong 7 ngày kể từ phân nhóm; giữ toàn bộ người đã phân nhóm trong mẫu số, không đếm trùng.
   - **Thông số:** α = 0,05 hai phía, power 80%, MDE +1 điểm phần trăm, tối thiểu 12.300 mỗi nhóm; baseline 8%; các con số của phương pháp đã được kiểm tra trước.
   - **Lịch:** nhận toàn bộ người đủ điều kiện trong 35 ngày, dự kiến 28.000 tổng; chờ thêm 7 ngày, phân tích cuối một lần khi dữ liệu hợp lệ.
   - **Ra mắt:** chỉ cân nhắc khi đủ mẫu và cửa sổ, cận dưới khoảng tin cậy 95% của hiệu ứng chính > 0, ước lượng điểm ≥ +0,5 điểm phần trăm, và cận trên tăng lỗi < +0,3 điểm phần trăm. Đây là quy tắc chấp nhận rủi ro, không chứng minh hiệu ứng thật vượt +0,5.
   - **Ngoại lệ:** nếu ngày 35 chưa đủ mẫu hoặc log/phân bổ chưa hợp lệ, không lùi lịch chỉ vì p-value; ghi rõ không đạt thiết kế hoặc chặn kết luận. Sự cố an toàn nghiêm trọng được xử lý ngay theo quy tắc đã chốt, không chờ ngày 42.

</details>

## Câu hỏi tự kiểm tra

### Tình huống và câu hỏi

Một sản phẩm có baseline kích hoạt 10%. Nhóm muốn phát hiện mức tăng lên 12%, dùng kiểm định hai phía với α = 0,05, power 80%, phân nhóm theo người dùng 1:1. Công cụ phù hợp với thiết kế ước lượng cần khoảng 3.843 người mỗi nhóm; nhóm làm tròn kế hoạch lên 4.000 người mỗi nhóm.

Có 1.000 người mới đủ điều kiện mỗi ngày, không trùng lặp và toàn bộ được đưa vào thử nghiệm. Chỉ số kích hoạt có cửa sổ 7 ngày. Bỏ qua độ trễ xử lý dữ liệu trong phép tính thời gian đơn giản.

1. MDE tuyệt đối và tương đối là bao nhiêu?
2. Tổng mẫu theo kế hoạch là bao nhiêu? Cần khoảng bao nhiêu ngày tiếp nhận mẫu nếu chỉ xét lưu lượng?
3. Nếu muốn phát hiện 10% → 11%, mẫu sẽ thay đổi theo hướng nào và xấp xỉ bao nhiêu lần khi giữ độ biến động gần như không đổi?
4. Nếu kết quả cuối có khoảng tin cậy `[−0,5; +2,5]` điểm phần trăm, có thể kết luận hai phiên bản không khác nhau không?
5. Một người trong nhóm nói “power 80% nghĩa là kết quả thắng có xác suất 80% là thật”. Hãy sửa câu này.
6. Nếu nhóm muốn phủ hai chu kỳ tuần và tiếp nhận mẫu đủ 14 ngày, khi nào mới có đủ cửa sổ quan sát cho người vào cuối cùng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. MDE là **2 điểm phần trăm**, tương đương **20% tương đối** so với baseline 10%.
2. Tổng 8.000 người; khoảng 8 ngày tiếp nhận nếu đạt đều 1.000 người mỗi ngày. Chưa thể coi ngày thứ 8 là ngày kết luận vì còn cửa sổ quan sát.
3. MDE tuyệt đối giảm một nửa nên mẫu tăng gần bốn lần. Tính lại công thức có `p̄` mới cho khoảng 14.752 người mỗi nhóm, không cần đúng bằng bốn lần số ban đầu.
4. Không. Khoảng còn bao gồm cả tác động âm và tác động dương đáng kể; kết quả chưa đủ phân biệt các khả năng đó. Nó không chứng minh tương đương.
5. Nếu hiệu ứng thật là mức đã dùng để thiết kế, quy trình có khoảng 80% khả năng bác bỏ H0 trong các lần lặp lại đáp ứng giả định. Đây không phải xác suất một kết luận cụ thể là thật.
6. Khoảng ngày 21, tức thêm 7 ngày sau khi đợt tiếp nhận 14 ngày kết thúc. Với lưu lượng giả định, mẫu thực tế khoảng 14.000 tổng, vượt mức tối thiểu; quy tắc thời gian này phải được định trước.

</details>

## Checklist trước khi xuất bản

- [ ] Đã ghi câu hỏi quyết định, A/B cụ thể và đúng một chỉ số chính cho so sánh xác nhận trong thiết kế đơn giản này.
- [ ] Đã xác định quần thể đủ điều kiện trước phân nhóm, đơn vị độc lập và quy tắc không đổi nhóm hoặc đếm trùng.
- [ ] Baseline lấy từ đúng quần thể, cùng định nghĩa chỉ số và cùng độ dài cửa sổ.
- [ ] MDE có cả đơn vị tuyệt đối và tương đối; δ trong công thức là tỷ lệ thập phân.
- [ ] Đã ghi α, một/hai phía, power và phương pháp tính phù hợp loại chỉ số, không dùng công thức tỷ lệ cho doanh thu trung bình.
- [ ] Đã ghi mẫu tối thiểu **mỗi nhóm** và tổng mẫu; kiểm tra lại số làm tròn với các hệ số đã dùng.
- [ ] Đã quy đổi lưu lượng thực sự tham gia thành lịch tiếp nhận, thời gian phủ chu kỳ, cửa sổ và độ trễ dữ liệu.
- [ ] Đã chốt quy tắc thiếu lưu lượng, dừng an toàn và thời điểm đọc hiệu quả trước khi xem kết quả.
- [ ] Đã có cách kiểm tra SRM, mất log, lẫn biến thể hoặc tương quan theo cụm; vấn đề chưa xử lý sẽ chặn kết luận.
- [ ] Đã tách ngưỡng giá trị với MDE; quy tắc ra mắt nêu rõ dùng ước lượng điểm hay yêu cầu chứng minh vượt một biên.
- [ ] Báo cáo dự kiến có hiệu ứng, khoảng tin cậy, chỉ số bảo vệ và giới hạn suy luận; không viết “không khác biệt” chỉ vì p ≥ α.
- [ ] Nếu có nhiều giả thuyết hoặc muốn dừng sớm theo hiệu quả, đã khóa phương pháp tương ứng; phân tích khám phá được ghi nhãn riêng.

## 11. Điểm cần nhớ

- Tính mẫu bắt đầu từ câu hỏi quyết định, chỉ số, baseline và đơn vị phân nhóm, không bắt đầu từ một con số “chuẩn”.
- `α` kiểm soát dương tính giả của quy trình; power mô tả khả năng phát hiện một hiệu ứng cụ thể. Cả hai không phải xác suất giả thuyết đúng sau khi có dữ liệu.
- MDE là mục tiêu độ nhạy của thiết kế, không phải mức tăng được bảo đảm và không tự động là ngưỡng giá trị kinh doanh.
- Hiệu ứng nhỏ cần nhiều mẫu; gần đúng, giảm MDE một nửa đòi hỏi mẫu gấp bốn.
- Có đủ số người không đồng nghĩa đã đủ thời gian quan sát, đủ chất lượng dữ liệu hoặc đủ cơ sở ra mắt.
- Khi đọc kết quả, luôn đặt độ lớn hiệu ứng và khoảng bất định cạnh ngưỡng giá trị, chỉ số bảo vệ và chi phí thực tế.

## Tài liệu tham khảo

1. [NIST/SEMATECH e-Handbook: Sample sizes required khi kiểm định tỷ lệ](https://itl.nist.gov/div898/handbook/prc/section2/prc242.htm). Tra quan hệ giữa mức ý nghĩa, power, độ lệch muốn phát hiện và cỡ mẫu trong xấp xỉ chuẩn; ví dụ trang này là **một tỷ lệ so với chuẩn**, không chép nguyên công thức cho A/B hai nhóm.
2. [statsmodels: power_proportions_2indep](https://www.statsmodels.org/stable/generated/statsmodels.stats.proportion.power_proportions_2indep.html). Tra thiết kế power cho hai tỷ lệ độc lập, phương sai dưới H0/H1, tỷ lệ cỡ mẫu và lựa chọn một/hai phía; dùng để đối chiếu giả định với công cụ nhóm dữ liệu chọn.
3. [American Statistical Association: Statement on Statistical Significance and P-Values](https://www.amstat.org/asa/files/pdfs/P-ValueStatement.pdf). Tra các nguyên tắc diễn giải p-value, phân biệt ý nghĩa thống kê với độ lớn hoặc tầm quan trọng của hiệu ứng và yêu cầu báo cáo minh bạch.
