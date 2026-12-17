# Xác định thời gian chạy theo chu kỳ hành vi và quy mô lưu lượng

> **Trọng tâm bài học:** Lập lịch A/B bằng cách kết hợp yêu cầu mẫu từng nhánh, chu kỳ hành vi và thời gian chờ chỉ số trưởng thành. **Nguyên tắc cốt lõi:** Chỉ đọc kết quả để quyết định khi các điều kiện đã chốt trước được đáp ứng; đạt mẫu sớm không thay thế được cửa sổ quan sát, và kéo dài lịch không tự sửa dữ liệu sai.

## Mục tiêu học tập

- Phân biệt thời gian tuyển người dùng vào thử nghiệm với thời gian chờ kết quả của họ trưởng thành.
- Ước lượng thời gian đạt mẫu từ lưu lượng đủ điều kiện và tỷ lệ phân bổ thực tế.
- Chọn chu kỳ hành vi cần bao phủ theo vấn đề sản phẩm, không mặc định mọi thử nghiệm đều chạy hai tuần.
- Lập ngày ngừng tuyển mẫu, ngày khóa dữ liệu và điều kiện dừng đã thống nhất trước khi chạy.
- Đánh giá khi nào lưu lượng quá nhỏ để một thử nghiệm A/B trả lời câu hỏi kinh doanh đúng hạn.

## 1. Bối cảnh và phạm vi lập lịch thử nghiệm

Một nhóm sản phẩm có thể thu đủ mẫu sau ba ngày nhưng vẫn chưa quan sát được hành vi cuối tuần. Một nhóm khác có thể chạy thử nghiệm suốt một tháng nhưng chỉ thu được vài trăm người dùng phù hợp. Trong cả hai trường hợp, số ngày đã trôi qua chưa đủ để kết luận thử nghiệm đã hoàn tất.

Lập lịch A/B là bài toán phối hợp **lượng mẫu, tính đại diện theo thời gian và độ trễ của kết quả**. Người quản lý sản phẩm cần biến những yếu tố đó thành một lịch ra quyết định khả thi, thay vì chọn một ngày kết thúc thuận tiện rồi hy vọng dữ liệu sẽ đủ.

Trong quản lý sản phẩm, lịch thử nghiệm phục vụ một quyết định cụ thể: có nên thay đổi trải nghiệm, ưu tiên tính năng hoặc điều chỉnh lộ trình hay không. Vì vậy, kế hoạch phải nêu cả **khi nào có thể đọc kết quả** và **kết quả đó thực sự nói về hành vi nào**.

## 2. Ba chiếc đồng hồ cần theo dõi

### 2.1. Đồng hồ tích lũy mẫu

Đây là thời gian cần để mỗi nhánh thu đủ số đơn vị phân tích theo thiết kế. Đơn vị có thể là người dùng, tài khoản, cửa hàng hoặc tổ chức, tùy đơn vị ngẫu nhiên hóa và tác động giữa các đối tượng.

Ví dụ, yêu cầu 15.000 tài khoản ở mỗi nhánh không thể thay bằng 15.000 lượt xem màn hình. Một tài khoản mở màn hình mười lần vẫn chỉ tạo một đơn vị độc lập nếu thử nghiệm ngẫu nhiên hóa theo tài khoản.

### 2.2. Đồng hồ hành vi và lịch kinh doanh

Đây là thời gian cần để quan sát những điều kiện sử dụng có ý nghĩa với câu hỏi đang kiểm chứng:

- Người dùng công cụ làm việc thường sử dụng khác nhau giữa ngày thường và cuối tuần.
- Người mua hàng có thể quay lại theo lịch nhận lương hoặc chương trình khuyến mại.
- Khách hàng doanh nghiệp có thể thực hiện tác vụ theo tuần, theo kỳ báo cáo hoặc theo tháng.
- Người mới tiếp xúc với một tính năng có thể phản ứng khác người đã dùng nhiều lần.

Ngẫu nhiên hóa đồng thời giúp hai nhánh được so sánh trong cùng bối cảnh lịch. Tuy nhiên, một thử nghiệm chỉ tuyển người dùng trong đợt giảm giá không tự chứng minh rằng hiệu quả sẽ giữ nguyên trong giai đoạn giá thông thường.

### 2.3. Đồng hồ trưởng thành của chỉ số

Một người vừa vào thử nghiệm chưa thể có kết quả “chuyển đổi trong bảy ngày” hoàn chỉnh. Sau khi ngừng tuyển mẫu, nhóm còn phải chờ đủ cửa sổ đo cho những người vào cuối cùng, rồi chờ dữ liệu được xử lý.

Phân biệt:

| Mốc thời gian | Ý nghĩa |
|---|---|
| Bắt đầu tuyển mẫu chính thức | Đơn vị đủ điều kiện bắt đầu được đưa vào phân tích theo thiết kế đã chốt |
| Ngừng tuyển mẫu | Không nhận thêm đơn vị mới cho tập phân tích đã định |
| Kết thúc quan sát | Đơn vị vào cuối cùng đã đi hết cửa sổ đo cần thiết |
| Khóa dữ liệu | Dữ liệu đã qua độ trễ xử lý và được kiểm tra đủ điều kiện phân tích |
| Ra quyết định | Đọc kết quả, cân nhắc giá trị sản phẩm, rủi ro và bước triển khai |

**Ngừng tuyển mẫu không đồng nghĩa tắt biến thể ngay.** Nếu tác động cần tiếp tục trong cửa sổ đo, việc tắt biến thể khi người dùng chưa được quan sát đủ sẽ thay đổi can thiệp đang đánh giá. Kế hoạch cần ghi rõ người đã được phân nhánh sẽ tiếp tục trải nghiệm nào trong giai đoạn chờ kết quả.

## 3. Xác định chu kỳ nào thực sự liên quan

### 3.1. Đi từ hành vi đích, không đi từ quy ước số tuần

Trước khi ước tính số ngày, hãy trả lời bốn câu hỏi:

1. Người dùng có cơ hội thực hiện hành vi đích với tần suất nào?
2. Trong một tuần hoặc một tháng, cơ hội đó thay đổi ra sao?
3. Tác động mong đợi xuất hiện ngay hay cần nhiều lần sử dụng?
4. Kết luận sẽ áp dụng cho giai đoạn nào: vận hành bình thường, mùa cao điểm hay một chiến dịch cụ thể?

Ví dụ:

| Bài toán sản phẩm | Nhịp cần xem xét | Hệ quả cho lịch chạy |
|---|---|---|
| Cải tiến luồng đăng ký có lưu lượng hằng ngày | Khác biệt nguồn người dùng và ngày trong tuần | Chọn các ngày tuyển mẫu bao phủ cơ cấu lưu lượng dự kiến |
| Nhắc hoàn thành công việc cá nhân | Nhịp ngày làm việc và cuối tuần | Một đợt vài ngày có thể bỏ sót bối cảnh quan trọng |
| Tăng duy trì sau bốn tuần | Thời gian kể từ lúc vào thử nghiệm | Phải chờ cohort cuối đi đủ bốn tuần; không thay bằng chỉ số ngày đầu |
| Thay đổi màn hình gia hạn hằng tháng | Lịch đến hạn của từng tài khoản | Đếm số tài khoản thực sự tới kỳ gia hạn, không đếm toàn bộ người truy cập |
| Trải nghiệm dành riêng cho đợt khuyến mại | Toàn bộ giai đoạn chiến dịch đã định | Kết luận có phạm vi chiến dịch; không tự suy rộng cho cả năm |

Một tài khoản chưa tới hạn gia hạn không phải một cơ hội gia hạn thất bại. Nếu thiết kế chỉ dành cho tài khoản đến hạn, mẫu và lưu lượng phải được tính trên tập đủ điều kiện đó.

### 3.2. Bao phủ trọn chu kỳ là lựa chọn thiết kế, không phải bảo đảm thống kê

Nếu có cơ sở cho rằng tuần là chu kỳ chính, nhóm có thể chọn tuyển mẫu theo các tuần trọn vẹn và bắt đầu, kết thúc tại cùng một ranh giới tuần. Cách này giúp kế hoạch có đủ cơ cấu ngày thường và cuối tuần, tránh chọn mốc dừng chỉ vì một ngày tăng đột biến.

Không có quy tắc phổ quát “đủ hai tuần là đúng”. Hai tuần có thể:

- Đủ bao phủ nhịp tuần nhưng chưa đủ lượng mẫu.
- Đủ mẫu nhưng quá ngắn cho hành vi mua lại sau một tháng.
- Bao phủ thời gian dài nhưng hầu như không có đơn vị đủ điều kiện.
- Rơi hoàn toàn vào kỳ nghỉ, nên không đại diện cho bối cảnh định triển khai.

Số chu kỳ tối thiểu cần được giải thích bằng hành vi và mục đích suy rộng. Bao phủ nhiều chu kỳ giúp nhìn thấy độ ổn định theo thời gian, nhưng không tự loại bỏ mọi ảnh hưởng mùa vụ hay mọi vấn đề dữ liệu.

### 3.3. Phân biệt ngày lịch và tuổi tiếp xúc

“Đã chạy 14 ngày” có thể chỉ có nghĩa là thử nghiệm tồn tại được 14 ngày. Người vào ngày cuối mới tiếp xúc được vài giờ.

Nếu giả thuyết là “sau nhiều lần sử dụng, người dùng thao tác nhanh hơn”, cần định nghĩa thời gian hoặc số cơ hội tiếp xúc cần thiết cho từng cohort. Không được lấy tuổi của thử nghiệm thay cho tuổi tiếp xúc của mọi người dùng.

Hiệu ứng mới lạ cũng cần được dự kiến: giao diện mới có thể gây tò mò ban đầu hoặc làm người dùng chậm lại trong lúc học. Khi quan tâm tác động bền vững, hãy thiết kế thời gian quan sát tương ứng và phân tích theo tuổi tiếp xúc đã định trước. Không tự loại bỏ tuần đầu sau khi thấy nó làm kết quả kém đẹp.

## 4. Tính lưu lượng có thể chuyển thành mẫu

### 4.1. Dùng số đơn vị mới, đủ điều kiện

Lưu lượng trên bảng tổng quan thường lớn hơn lưu lượng có thể tham gia thử nghiệm. Cần đi qua các lớp lọc thực tế:

```mermaid
flowchart TD
    P["Lưu lượng sản phẩm"] --> E["Đơn vị đủ điều kiện trước can thiệp"]
    E --> U["Chỉ lấy đơn vị chưa từng được tuyển"]
    U --> T["Phần lưu lượng được cấp cho thử nghiệm"]
    T --> A["Phân ngẫu nhiên vào A"]
    T --> B["Phân ngẫu nhiên vào B"]
    A --> M["Đạt mẫu từng nhánh và bao phủ chu kỳ đã chọn"]
    B --> M
    M --> W["Ngừng tuyển và chờ cohort cuối đủ cửa sổ W"]
    W --> L["Chờ độ trễ L và kiểm tra dữ liệu"]
    L --> R["Khóa dữ liệu rồi đọc kết quả theo kế hoạch"]
```

Các nút sau phân nhánh thể hiện điều kiện của cả thử nghiệm, không phải bộ lọc chỉ giữ người có sự kiện thành công. Mẫu số vẫn gồm mọi đơn vị thuộc tập phân tích đã chốt, kể cả người không thực hiện hành vi đích trong cửa sổ hợp lệ.

Không cộng người dùng quay lại qua nhiều ngày như những người mới. Nếu ngẫu nhiên hóa theo tài khoản, cần giữ phân nhánh nhất quán khi tài khoản đổi thiết bị hoặc quay lại vào ngày khác.

Có thể ước tính:

```text
r = số đơn vị mới đủ điều kiện mỗi ngày × tỷ lệ được đưa vào thử nghiệm
r_A = r × tỷ lệ phân bổ cho A
r_B = r × tỷ lệ phân bổ cho B
```

Điều kiện đủ phải được xác định bằng thông tin không bị biến thể làm thay đổi, hoặc bằng một thiết kế kích hoạt đã được xác định rõ. Chỉ đếm những người đã bấm một nút mà chính biến thể đang cố làm tăng lượt bấm có thể tạo tập phân tích lệch giữa hai nhánh.

### 4.2. Phân biệt cấp lưu lượng và chia nhánh

Hai phát biểu sau khác nhau:

- “Đưa 40% người dùng đủ điều kiện vào thử nghiệm.”
- “Chia số người trong thử nghiệm theo tỷ lệ 50/50.”

Nếu có 3.000 tài khoản mới đủ điều kiện mỗi ngày, cấp 40% cho thử nghiệm và chia đều:

```text
r = 3.000 × 40% = 1.200 tài khoản/ngày
r_A = r_B = 1.200 × 50% = 600 tài khoản/ngày/nhánh
```

60% không tham gia không phải tự nhiên trở thành nhóm đối chứng. Nhóm đối chứng A là phần được phân ngẫu nhiên theo thiết kế thử nghiệm.

### 4.3. Với lưu lượng biến động, dùng dự báo theo ngày

Lấy một ngày cao điểm nhân lên cho cả tháng dễ làm lịch kết thúc quá lạc quan. Nên dự báo từ các giai đoạn có cơ cấu tương tự, xét:

- Mỗi ngày trong tuần có bao nhiêu đơn vị đủ điều kiện mới.
- Nguồn lưu lượng nào sắp thay đổi vì quảng cáo, phát hành hoặc mùa vụ.
- Bao nhiêu lưu lượng bị dành cho các thử nghiệm khác.
- Tỷ lệ cấp lưu lượng có tăng dần hay bị giới hạn bởi rủi ro.
- Tập người dùng đủ điều kiện có cạn dần hay liên tục được bổ sung.

Với tập tài khoản hiện hữu hữu hạn, tốc độ tuyển mới thường giảm khi nhiều tài khoản đã được phân nhánh. Một tỷ lệ trung bình cố định có thể không còn phù hợp. Khi đó, dùng dự báo tích lũy theo ngày hoặc theo lịch tới hạn thay vì giả định mỗi ngày lại có một tập người hoàn toàn mới.

## 5. Chuyển yêu cầu mẫu thành thời gian tuyển

### 5.1. Lượng mẫu là đầu vào của lịch, không phải kết quả của lịch

Trước khi tính ngày, nhóm phải chốt hoặc ước lượng có cơ sở:

- Chỉ số chính và cách tính.
- Mức nền dự kiến.
- Mức thay đổi nhỏ nhất đáng quan tâm và muốn phát hiện, thường gọi là MDE.
- Mức sai lầm loại I và công suất thống kê mục tiêu.
- Số nhánh, tỷ lệ phân bổ và đơn vị ngẫu nhiên hóa.
- Phương pháp phân tích, gồm việc có điều chỉnh cho kiểm định nhiều lần hoặc dữ liệu theo cụm hay không.

Bài học này dùng kích thước mẫu đã được xác định từ một thiết kế phù hợp. Không suy ngược rằng “có hai tuần nên cần đúng lượng mẫu hai tuần mang lại”. Nếu phải giảm kỳ vọng để vừa thời hạn, cần nói rõ thử nghiệm sẽ chỉ phát hiện được tác động lớn hơn hoặc chỉ cung cấp độ chính xác thấp hơn.

### 5.2. Công thức khi tốc độ tuyển tương đối ổn định

Gọi:

- `n_A`, `n_B`: số đơn vị yêu cầu ở A và B.
- `r_A`, `r_B`: số đơn vị mới dự kiến mỗi ngày ở A và B.
- `D_mẫu`: số ngày tuyển để đáp ứng yêu cầu của cả hai nhánh.

Khi các tốc độ là dương:

```text
D_mẫu = làm tròn lên [max(n_A / r_A, n_B / r_B)]
```

Với hai nhánh chia đều và cùng yêu cầu `n`:

```text
D_mẫu = làm tròn lên [(2 × n) / r]
```

Cần kiểm tra mẫu từng nhánh. Nếu phân bổ không đều, tổng mẫu đạt mục tiêu chưa chắc nhánh nhỏ đã đủ. Đồng thời, không giữ nguyên yêu cầu mẫu của thiết kế 50/50 rồi tùy tiện đổi sang 90/10; thiết kế mới cần được tính lại công suất và mẫu theo phân bổ mới.

Nếu một nhánh không có lưu lượng hoặc chỉ có rất ít đơn vị ngẫu nhiên hóa độc lập, phép chia tổng lưu lượng không giải quyết được vấn đề thiết kế.

### 5.3. Công thức khi tốc độ thay đổi theo ngày

Thay tốc độ trung bình bằng lượng mẫu dự kiến của từng ngày:

```text
N_A(t) = tổng số đơn vị mới dự kiến vào A từ ngày 1 đến ngày t
N_B(t) = tổng số đơn vị mới dự kiến vào B từ ngày 1 đến ngày t

Chọn ngày t đầu tiên mà:
N_A(t) ≥ n_A và N_B(t) ≥ n_B
```

Sau đó áp dụng ràng buộc chu kỳ và lịch quan sát. Đây là cơ sở để lập ba kịch bản lưu lượng thấp, cơ sở và cao thay vì hứa một ngày duy nhất với độ chắc chắn giả tạo.

### 5.4. Ghép yêu cầu mẫu với yêu cầu chu kỳ

Gọi `D_chu_kỳ` là thời gian tuyển tối thiểu đã chọn để bao phủ bối cảnh hành vi cần thiết. Một mốc xuất phát là:

```text
D_tuyển_cơ_sở = max(D_mẫu, D_chu_kỳ)
```

Nếu kế hoạch yêu cầu các tuần tuyển trọn vẹn và bắt đầu tại ranh giới tuần:

```text
D_tuyển = 7 × làm tròn lên (D_tuyển_cơ_sở / 7)
```

Làm tròn theo tuần chỉ phù hợp khi tuần là ranh giới đã chọn cho thiết kế đó. Với lịch gia hạn, kỳ báo cáo hoặc chiến dịch, cần dùng những ranh giới tương ứng chứ không ép mọi tình huống vào bội số của bảy.

## 6. Cộng thời gian trưởng thành và độ trễ dữ liệu

Nếu mọi đơn vị được tuyển đều phải có một cửa sổ kết quả dài `W` ngày, và dữ liệu cần thêm `L` ngày để ổn định sau khi sự kiện cuối được quan sát, lịch đơn giản là:

```text
Thời gian từ bắt đầu tuyển chính thức tới khóa dữ liệu
    = D_tuyển + W + L
```

Đây là lịch bảo thủ cho một phân tích theo cửa sổ cố định, chờ đầy đủ kết quả của cohort cuối. `W` được tính từ mốc chỉ số đã định, chẳng hạn thời điểm phân nhánh hoặc lần kích hoạt hợp lệ, không nhất thiết từ lúc mở thử nghiệm cho toàn sản phẩm.

Ví dụ: chỉ số là tỷ lệ hoàn thành tác vụ trong `7 × 24 giờ` kể từ khi phân nhánh. Tại ngày ngừng tuyển, nhóm không được gán những người mới vào là “không hoàn thành” chỉ vì họ chưa có đủ bảy ngày.

Những cách xử lý có thể hợp lệ nhưng phải được thiết kế trước:

- Chờ cửa sổ của toàn bộ cohort đã tuyển trưởng thành.
- Khóa một cohort tuyển trước một mốc định sẵn và chỉ phân tích cohort đó khi đã trưởng thành.
- Dùng phương pháp phân tích thời gian tới sự kiện có xử lý kiểm duyệt phù hợp.

Không tự chuyển phương pháp chỉ vì muốn đọc sớm. “Chỉ phân tích người đã có kết quả” cũng không tương đương chờ đủ cửa sổ: việc có kết quả sớm có thể liên quan trực tiếp tới biến thể.

Với các chỉ số chậm như hoàn tiền hoặc doanh thu sau gia hạn, `W` phải phản ánh quy tắc ghi nhận đã chọn. Không lấy tốc độ có sự kiện mua ban đầu làm tốc độ hoàn tất chỉ số doanh thu ròng.

## 7. Sản phẩm mẫu: kế hoạch hoàn chỉnh cho cải tiến khởi đầu

### 7.1. Câu hỏi và giả định học tập

Một sản phẩm quản lý công việc cá nhân muốn kiểm tra luồng hướng dẫn mới. Giả thuyết là luồng mới giúp tài khoản mới tạo và hoàn tất tác vụ đầu tiên dễ hơn.

Các số dưới đây là dữ liệu giả định để minh họa cách lập lịch, không phải chuẩn chung cho ngành:

| Tham số | Giá trị đã chốt cho ví dụ |
|---|---|
| Đơn vị ngẫu nhiên hóa | Tài khoản cá nhân mới |
| Chỉ số chính | Tỷ lệ tạo và hoàn tất tác vụ đầu tiên trong 7 × 24 giờ từ lúc phân nhánh |
| Tỷ lệ nền dự kiến | 10% |
| MDE | Tăng 1 điểm phần trăm tuyệt đối, từ 10% lên 11%, tương đương tăng tương đối 10% |
| Thiết kế thống kê | Hai nhánh 50/50, kiểm định hai phía, mức ý nghĩa 5%, công suất mục tiêu 80% |
| Yêu cầu mẫu dùng để lập lịch | Khoảng 15.000 tài khoản/nhánh, đã làm tròn lên từ ước tính mẫu cho hai tỷ lệ độc lập |
| Tài khoản mới đủ điều kiện mỗi ngày | 3.000, chưa từng tham gia thử nghiệm này |
| Tỷ lệ cấp cho thử nghiệm | 40% |
| Chu kỳ tuyển tối thiểu của kế hoạch này | 14 ngày; nhóm muốn bao phủ hai tuần đầy đủ vì cơ cấu sử dụng khác giữa ngày thường và cuối tuần |
| Ranh giới tuyển mẫu | Bắt đầu và kết thúc ở cùng ranh giới tuần |
| Cửa sổ kết quả `W` | 7 ngày |
| Độ trễ dữ liệu `L` | 1 ngày |

Con số 15.000 là đầu vào xấp xỉ phục vụ ví dụ. Trong một thử nghiệm thật, cần tính lại theo phương pháp, tỷ lệ nền và các giả định thực tế; nó không dùng chung cho mọi chỉ số có tỷ lệ nền 10%.

### 7.2. Tính thời gian tuyển

```text
Lưu lượng vào thử nghiệm = 3.000 × 40% = 1.200 tài khoản/ngày
Lưu lượng mỗi nhánh = 1.200 × 50% = 600 tài khoản/ngày

D_mẫu = làm tròn lên (15.000 / 600) = 25 ngày
D_tuyển_cơ_sở = max(25, 14) = 25 ngày
D_tuyển = 7 × làm tròn lên (25 / 7) = 28 ngày
```

Tại tốc độ giả định không đổi:

```text
Mẫu dự kiến sau 28 ngày = 28 × 1.200 = 33.600 tài khoản
Mỗi nhánh dự kiến có 16.800 tài khoản
```

Kế hoạch tuyển dài hơn ngưỡng đạt mẫu vì nhóm đã chọn ranh giới tuần đầy đủ trước khi chạy. Việc có thêm mẫu này không cho phép nhìn kết quả hằng ngày rồi dừng ở ngày có lợi nhất.

### 7.3. Tính ngày có thể đọc kết quả

```text
Tuyển mẫu:                 28 ngày
Chờ cohort cuối trưởng thành: 7 ngày
Chờ dữ liệu ổn định:        1 ngày
Tổng tới khóa dữ liệu:     36 ngày
```

Mốc 36 ngày tính từ lúc bắt đầu tuyển chính thức. Khi triển khai thực tế, ghi thời điểm bắt đầu và kết thúc theo timestamp cùng một múi giờ, thay vì chỉ ghi “hết ngày 28”, để tránh lệch cửa sổ.

Nếu có ba ngày tăng tải trước giai đoạn chính thức và thiết kế không tính dữ liệu giai đoạn tăng tải, tổng thời gian từ lúc bắt đầu tăng tải tới khóa dữ liệu sẽ là `3 + 36 = 39 ngày`. Thời gian chuẩn bị công cụ đo, kiểm tra chất lượng và họp quyết định cần được đặt riêng trên lịch nếu có.

### 7.4. Kiểm tra độ nhạy theo lưu lượng

Giữ nguyên yêu cầu mẫu, chu kỳ tuyển tối thiểu 14 ngày, ranh giới tuần, `W = 7` và `L = 1`:

| Lưu lượng thực sự vào thử nghiệm/ngày | Mỗi nhánh/ngày | Số ngày đạt mẫu | Tuyển trọn tuần theo kế hoạch | Tới khóa dữ liệu, chưa tính tăng tải |
|---:|---:|---:|---:|---:|
| 600 | 300 | 50 | 56 | 64 ngày |
| 1.200 | 600 | 25 | 28 | 36 ngày |
| 3.000 | 1.500 | 10 | 14 | 22 ngày |

Dòng cuối cho thấy lưu lượng lớn có thể làm mẫu đủ rất nhanh, nhưng nhóm vẫn chờ đủ thời gian tuyển tối thiểu đã chọn. Dòng đầu cho thấy hai tuần không thể thay thế lượng mẫu còn thiếu.

Đây là dự báo dựa trên tốc độ không đổi. Nếu thứ Bảy và Chủ nhật có tốc độ tuyển khác ngày thường, cần kiểm tra lại bằng lượng tích lũy từng ngày.

### 7.5. Sản phẩm đầu ra: lịch và bảng quyết định đã điền

Nhóm dùng các giả định ở trên để hoàn thành bản kế hoạch sau **trước khi chạy**. Đây là phương án minh họa, chưa phải kết quả quan sát của một thử nghiệm thực tế. Gọi `t0` là 00:00 UTC thứ Hai bắt đầu tuyển chính thức; một ngày bằng 24 giờ, các khoảng tuyển lấy đầu khoảng và không lấy cuối khoảng.

| Hạng mục | Quy tắc đã chốt cho trường hợp mẫu |
|---|---|
| Quyết định cần hỗ trợ | Có tiếp tục đưa luồng hướng dẫn mới vào kế hoạch triển khai hay cần sửa và kiểm chứng lại; lịch khả thi không đồng nghĩa biến thể sẽ thắng |
| Tập phân tích | Tài khoản cá nhân mới đủ điều kiện trước can thiệp, phân nhánh ổn định theo tài khoản; giữ cả tài khoản không phát sinh hành vi đích |
| Tuyển cơ sở | Từ `t0` đến trước `t0 + 28 ngày`; kỳ vọng 16.800 tài khoản/nhánh, nhưng phải kiểm tra số tuyển thực tế |
| Trưởng thành và khóa | Ngừng nhận tài khoản mới tại mốc đã chọn; giữ trải nghiệm A/B của người đã tuyển tới hết cửa sổ riêng của họ; dự kiến kết thúc quan sát tại `t0 + 35 ngày`, khóa tại `t0 + 36 ngày` nếu dữ liệu đạt kiểm tra chất lượng |
| Theo dõi trong khi chạy | Kỹ sư theo dõi lỗi và phân nhánh hằng ngày; nhà phân tích theo dõi số tuyển, độ đầy đủ và độ trễ sự kiện; PM ghi nhận biến động bối cảnh, không dùng kết quả hiệu quả để chọn ngày dừng |
| Điều chỉnh tuyển được định trước | Kiểm tra số tuyển thực tế ở ngày 28; nếu còn thiếu nhánh nào thì chuyển sang mốc ngày 35, rồi tối đa ngày 42. Chỉ dùng tiến độ tuyển và điều kiện chất lượng cho điều chỉnh này, không dùng p-value hoặc mức tăng quan sát |
| Mốc khóa tương ứng | Nếu ngừng tuyển ở ngày 35 thì dự kiến khóa ngày 43; nếu ngừng ở ngày 42 thì dự kiến khóa ngày 50. Độ trễ dữ liệu thực tế vượt một ngày thì chưa khóa và phải báo lịch mới |
| Trách nhiệm đọc | Nhà phân tích xác nhận dữ liệu và phân tích theo thiết kế đã duyệt; PM cùng nhóm sản phẩm cân nhắc ước lượng tác động, độ bất định và chỉ số bảo vệ tại mốc đọc chính thức |

| Điều kiện tại mốc kiểm tra | Hành động của nhóm | Giới hạn kết luận |
|---|---|---|
| Tại mốc ngày 28, 35 hoặc 42: đủ ít nhất 15.000 tài khoản mỗi nhánh, chu kỳ đã đủ, dữ liệu hợp lệ | Ngừng tuyển tại mốc đầu tiên đạt điều kiện; tiếp tục quan sát cohort cuối, chờ một ngày xử lý rồi kiểm tra trước khi khóa | Chưa tuyên bố thắng ngay tại ngày ngừng tuyển |
| Ngày 28 hoặc 35 còn thiếu mẫu, không có sự cố chất lượng hay an toàn | Dùng mốc tuần tiếp theo trong giới hạn ngày 42 đã chốt; cập nhật lịch phụ thuộc trên lộ trình | Không gọi gia hạn là cách “chờ đến khi có ý nghĩa” |
| Ngày 42 vẫn có nhánh dưới 15.000 | Ngừng tuyển theo giới hạn, chờ trưởng thành và ghi nhận thiếu mẫu; không tự chạy tiếp | Có thể báo ước lượng và độ bất định phù hợp, nhưng không tuyên bố đã đạt mục tiêu công suất ban đầu |
| Có tài khoản bị đổi nhánh hoặc mất bản ghi phân nhánh làm không xác định được trải nghiệm | Chặn đọc tác động, điều tra và ghi phạm vi dữ liệu bị ảnh hưởng; nếu không khôi phục được tính hợp lệ thì thiết kế lượt xác nhận mới | Chờ thêm ngày không hợp thức hóa dữ liệu hỏng |
| Xác nhận dù chỉ một sự cố mất tác vụ đã lưu do biến thể mới gây ra | Kỹ sư dừng biến thể theo quy tắc an toàn này, bảo vệ người dùng; nhóm ghi nhận thời điểm và thay đổi can thiệp | Dừng vì an toàn không phải bằng chứng A thắng theo kiểm định ban đầu |

**Bốn lựa chọn thiết kế và lý do:**

1. **Kiểm tra từng nhánh thay vì tổng mẫu:** chia ngẫu nhiên không bảo đảm hai nhánh luôn bằng nhau; mốc 28 ngày là dự báo chứ không thay điều kiện mẫu thực tế.
2. **Chọn ranh giới tuần trước khi chạy:** 28 ngày thỏa mẫu kỳ vọng và bao phủ cơ cấu tuần đã chọn; không chuyển sang một mốc thuận lợi sau khi thấy hiệu quả từng ngày.
3. **Tách tuyển và quan sát:** tài khoản vào sát mốc ngừng tuyển vẫn được đủ bảy ngày trải nghiệm. Không coi chưa trưởng thành là không chuyển đổi hoặc tắt biến thể sớm làm đổi câu hỏi.
4. **Định trước nhánh thiếu mẫu và sự cố:** giới hạn ngày 42 giữ chi phí chờ hữu hạn; lỗi chất lượng và mất tác vụ có đường xử lý riêng thay vì bị che dưới lý do “chạy lâu hơn”.

## 8. Tăng tải có kiểm soát mà không làm mơ hồ lịch phân tích

Tăng tải dần giúp phát hiện rủi ro trước khi mở rộng, chẳng hạn bắt đầu với tỷ lệ nhỏ rồi tăng khi dữ liệu và chỉ số an toàn ổn định. Nhưng thời gian tăng tải không tự nhiên được tính hoặc loại khỏi phân tích.

Trước khi chạy, cần xác định:

- Giai đoạn nào chỉ để kiểm tra kỹ thuật và an toàn.
- Giai đoạn nào được đưa vào tập phân tích chính.
- Tỷ lệ cấp lưu lượng và tỷ lệ chia nhánh tại mỗi giai đoạn.
- Cách giữ phân nhánh cho người đã tham gia khi tỷ lệ cấp lưu lượng tăng.
- Điều kiện nào khiến việc sửa biến thể tạo ra một phiên bản can thiệp mới.

Có thể tính dữ liệu tăng tải nếu nó tương thích với thiết kế và phương pháp phân tích đã định, biến thể không đổi, cơ chế phân bổ được ghi nhận đầy đủ và các giả định liên quan được đáp ứng. Không gộp máy móc dữ liệu từ những phiên bản sản phẩm khác nhau chỉ để đạt mẫu sớm hơn.

Nếu chỉ đưa giai đoạn chính thức vào phân tích, hãy thể hiện rõ ngày bắt đầu giai đoạn đó. Không âm thầm đổi mốc bắt đầu sau khi xem kết quả theo ngày.

## 9. Khi lưu lượng quá nhỏ hoặc thời hạn quá ngắn

### 9.1. Đánh giá tính khả thi trước khi xây biến thể

Giả sử nhóm cần quyết định trong 28 ngày tính từ khi bắt đầu tuyển chính thức, vẫn cần bảy ngày trưởng thành và một ngày chờ dữ liệu như ví dụ. Chỉ còn tối đa 20 ngày để tuyển mẫu.

Nếu giữ yêu cầu tuần trọn vẹn và mốc bắt đầu ở ranh giới tuần, có thể tuyển hai tuần, tức 14 ngày, trước khi dành thời gian cho cửa sổ kết quả. Ở tốc độ 1.200 tài khoản/ngày:

```text
Tổng mẫu = 14 × 1.200 = 16.800
Mỗi nhánh = 8.400 < 15.000 yêu cầu
```

Kế hoạch không đáp ứng mục tiêu ban đầu. Việc chờ đến sát hạn rồi báo “chưa có ý nghĩa thống kê” chỉ chuyển một vấn đề khả thi đã biết thành một sự chậm trễ của lộ trình.

### 9.2. Những đòn bẩy có thể cân nhắc

| Đòn bẩy | Cần kiểm tra trước khi chọn |
|---|---|
| Tăng tỷ lệ lưu lượng vào thử nghiệm | Có đủ lưu lượng chưa phân nhánh, mức rủi ro chấp nhận được và không phá phân bổ của thử nghiệm khác không? |
| Chọn nhóm người dùng có liên quan hơn | Có cơ sở xác định nhóm trước can thiệp không, và kết luận sẽ chỉ áp dụng cho nhóm nào? |
| Thiết kế thay đổi mạnh hơn | Thay đổi có khả năng tạo giá trị đủ lớn không, hay chỉ tăng độ nổi bật mà không giải quyết vấn đề? |
| Chấp nhận chỉ phát hiện tác động lớn hơn | MDE mới có còn phù hợp với quyết định kinh doanh không? Phải tính lại mẫu và ghi rõ trước khi đọc kết quả. |
| Chọn chỉ số xuất hiện sớm hơn | Chỉ số đó có thực sự đại diện cho giá trị cần kiểm chứng không, hay chỉ là tín hiệu trung gian? |
| Dùng phương pháp giảm phương sai phù hợp | Có dữ liệu và chuyên môn để bảo đảm cách làm hợp lệ không? |
| Kéo dài lịch | Bối cảnh sản phẩm có đủ ổn định và chi phí chờ có chấp nhận được không? |
| Dùng bằng chứng khác trước A/B | Phỏng vấn, kiểm thử khả dụng hoặc kiểm chứng nhu cầu có giải quyết bất định hiện tại tốt hơn không? |

Không thể bù thiếu mẫu bằng cách coi các phiên sử dụng lặp lại của một người là nhiều người độc lập. Nếu ngẫu nhiên hóa theo tổ chức hoặc cửa hàng, cần tính đến dữ liệu theo cụm; nhiều lượt thao tác trong một số ít tổ chức không tương đương nhiều tổ chức độc lập.

Tăng lưu lượng cũng không rút ngắn cửa sổ hành vi bắt buộc. Mười lần lưu lượng không làm chỉ số duy trì sau bốn tuần trưởng thành trong ba ngày.

### 9.3. Chấp nhận một kết quả chưa đủ kết luận

Nếu không thể đạt độ chính xác cần thiết trong ngân sách thời gian, có thể chọn không chạy A/B lúc này hoặc chạy như một bước học có giới hạn. Khi đó cần ghi rõ điều chưa thể kết luận.

Kết quả không phân biệt rõ hai nhánh không chứng minh rằng chúng tương đương. Để tuyên bố tương đương hoặc không thua kém cần thiết kế, biên chấp nhận và lượng mẫu phù hợp cho câu hỏi đó.

## 10. Quy tắc dừng phải được thống nhất trước

### 10.1. Với thiết kế cỡ mẫu hoặc thời gian cố định

Kế hoạch cần ghi ngày kiểm tra chính thức, lượng mẫu mục tiêu và cách xử lý nếu lưu lượng thực tế khác dự báo. Một lựa chọn là định trước các mốc tuần để kiểm tra **tiến độ tuyển**, với ngày tối đa rõ ràng. Việc điều chỉnh theo tiến độ không được trở thành cơ hội xem hiệu quả rồi chọn điểm dừng thuận lợi.

Tránh những cách làm sau:

- Thấy kết quả tốt vào ngày thứ tư thì dừng, dù kế hoạch yêu cầu tuyển đủ chu kỳ và mẫu.
- Kết quả gần ngưỡng mong muốn nên liên tục cộng thêm vài ngày.
- Kết quả xấu ở tuần đầu nên xóa dữ liệu tuần đó rồi coi tuần sau là bắt đầu.
- Đọc nhiều phân khúc rồi chỉ giữ nhóm có kết quả tốt để tuyên bố thành công cho toàn bộ sản phẩm.

Kiểm định theo thiết kế cố định không tự giữ nguyên mức sai lầm đã chọn nếu nhóm liên tục nhìn và dừng theo kết quả quan sát được.

### 10.2. Nếu cần quyết định sớm, thiết kế cách đọc tuần tự từ đầu

Thiết kế tuần tự có thể cho phép đọc ở nhiều mốc hoặc theo dõi liên tục với phương pháp kiểm soát sai lầm thích hợp. Nó cần ranh giới dừng, quy tắc phân tích và phạm vi kết luận rõ ràng.

Đọc tuần tự không có nghĩa được bỏ qua chu kỳ hành vi hoặc cửa sổ kết quả. Một quy tắc thống kê có thể cho phép dừng sớm nhưng kết luận vẫn chỉ mô tả dữ liệu và bối cảnh thực sự được quan sát. Nếu mục tiêu là tác động dài hạn, dữ liệu ngắn hạn không tự trả lời được.

### 10.3. Tách dừng vì an toàn khỏi tuyên bố biến thể thắng

Có thể cần dừng hoặc quay lui khi xuất hiện lỗi nghiêm trọng, mất dữ liệu, giao dịch sai hay chỉ số an toàn vượt ngưỡng đã định. Đây là quyết định bảo vệ người dùng và hệ thống.

Sau khi dừng vì sự cố, cần kiểm tra dữ liệu và giới hạn kết luận. Không lấy một lần dừng khẩn cấp làm bằng chứng rằng biến thể còn lại đã thắng theo thiết kế ban đầu.

## 11. Theo dõi trong lúc chạy và ghi nhận thay đổi

Theo dõi hằng ngày vẫn có ích, ngay cả khi chưa được đọc hiệu quả để dừng sớm. Những nội dung cần theo dõi gồm:

| Nội dung theo dõi | Câu hỏi cần trả lời |
|---|---|
| Mẫu mới và mẫu tích lũy từng nhánh | Tiến độ thực tế có còn phù hợp dự báo không? |
| Tỷ lệ phân bổ | Có dấu hiệu lệch bất thường so với tỷ lệ ngẫu nhiên hóa dự kiến không? |
| Tính nhất quán của phân nhánh | Một tài khoản có bị đổi nhánh hoặc thấy nhiều biến thể ngoài thiết kế không? |
| Độ đầy đủ của sự kiện | Hai nhánh có được ghi nhận với cùng tiêu chuẩn và độ trễ không? |
| Độ trưởng thành | Có bao nhiêu đơn vị đã đi hết cửa sổ đo? |
| Chỉ số bảo vệ | Có vấn đề gây hại cần xử lý theo quy tắc an toàn không? |
| Bối cảnh sản phẩm | Có chiến dịch, sự cố hoặc thay đổi lớn làm khác đi câu hỏi đang kiểm chứng không? |

Nếu lưu lượng thấp hơn dự báo, cập nhật ngày dự kiến và xử lý theo quy tắc đã định. Nếu có lệch phân bổ bất thường hoặc lỗi ghi sự kiện, cần điều tra trước khi đọc tác động. Chờ thêm ngày không tự sửa dữ liệu sai.

Một ghi chép thay đổi tối thiểu nên có thời điểm, điều gì thay đổi, lý do, phạm vi ảnh hưởng và quyết định giữ hay loại giai đoạn dữ liệu theo nguyên tắc nào. Nếu cần thay đổi thiết kế ngoài kế hoạch, ghi rõ đây là thay đổi trước hay sau khi đã xem kết quả và có cần một thử nghiệm xác nhận mới hay không.

## 12. Mẫu kế hoạch thời gian có thể dùng lại

```text
Quyết định sản phẩm cần hỗ trợ:
Giả thuyết và hành vi đích:
Đối tượng và điều kiện đủ trước can thiệp:
Đơn vị ngẫu nhiên hóa / đơn vị phân tích:
Chỉ số chính và thời điểm bắt đầu cửa sổ đo:
Mức nền / MDE / giả định thống kê:
Yêu cầu mẫu theo từng nhánh:

Số đơn vị mới đủ điều kiện dự kiến theo ngày:
Tỷ lệ cấp lưu lượng cho thử nghiệm:
Tỷ lệ phân bổ giữa các nhánh:
Kịch bản lưu lượng thấp / cơ sở / cao:
Ngày dự kiến đạt mẫu theo từng kịch bản:

Chu kỳ hành vi cần bao phủ và lý do:
Thời gian tuyển tối thiểu:
Ranh giới lịch và múi giờ:
Giai đoạn tăng tải có / không được tính vào phân tích:
Thời điểm bắt đầu tuyển chính thức:
Thời điểm ngừng tuyển dự kiến:
Quy tắc điều chỉnh theo tiến độ tuyển:
Thời điểm tuyển tối đa:

Cửa sổ kết quả cần chờ cho cohort cuối:
Trải nghiệm của người đã phân nhánh trong thời gian chờ:
Độ trễ dữ liệu:
Thời điểm khóa dữ liệu dự kiến:
Mốc đọc kết quả và người chịu trách nhiệm quyết định:

Thiết kế đọc cố định hay tuần tự:
Ngưỡng an toàn và hành động khi vượt ngưỡng:
Điều kiện dữ liệu không hợp lệ:
Cách xử lý nếu hết thời gian mà chưa đủ mẫu:
Phạm vi có thể suy rộng của kết luận:
```

Một kế hoạch tốt không chỉ có ô “ngày kết thúc”. Nó giải thích được vì sao ngày đó đáp ứng câu hỏi sản phẩm và điều gì sẽ xảy ra nếu các giả định không đúng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy 100.000 phiên/ngày để dự báo thử nghiệm ngẫu nhiên hóa theo tài khoản | Một người tạo nhiều phiên; ước lượng tốc độ tích lũy đơn vị độc lập bị phóng đại | Sai: đếm phiên. Đúng: đếm tài khoản mới đủ điều kiện, chưa tuyển; kiểm tra số định danh duy nhất từng ngày trước khi tính tốc độ |
| Tính 40% cấp lưu lượng như thể mỗi nhánh được 40% toàn bộ người đủ điều kiện | Nhầm cấp lưu lượng với chia nhánh khiến lịch ngắn đi một nửa trong thiết kế 50/50 | Với 3.000 tài khoản/ngày, tính `3.000 × 40% × 50% = 600` cho mỗi nhánh; ghi riêng hai tỷ lệ trong kế hoạch |
| Thấy tổng mẫu đủ nên dừng dù nhánh nhỏ chưa đủ | Phân bổ không đều hoặc lỗi phân bổ bị che bởi tổng mẫu, làm độ chính xác không đạt kế hoạch | Kiểm tra `n_A/r_A` và `n_B/r_B`, lấy mốc chậm hơn; nếu tỷ lệ quan sát lệch bất thường thì điều tra chất lượng thay vì chỉ chờ thêm |
| Hết hai tuần là mặc định kết thúc, hoặc đủ mẫu ba ngày là chốt | Dùng số tuần như bảo đảm thống kê, hoặc bỏ qua cơ cấu hành vi theo thời gian | Tính `max(D_mẫu, D_chu_kỳ)` rồi áp dụng ranh giới lịch đã chọn; nêu lý do chu kỳ gắn với hành vi đích |
| Tại ngày ngừng tuyển, gán mọi tài khoản chưa mua là thất bại | Người vào cuối chưa được đủ cửa sổ; trộn tuổi quan sát có thể gây lệch kết luận | Chờ cohort cuối đủ `W` rồi thêm `L`; giữ trải nghiệm được phân nhánh theo thiết kế trong lúc chờ |
| Kéo dài mỗi ngày vì kết quả “sắp đạt ngưỡng” | Dừng phụ thuộc kết quả quan sát trong thiết kế cố định làm sai kiểm soát sai lầm | Chốt quy tắc kiểm tra tiến độ không dựa vào hiệu quả, mốc tối đa và cách xử lý thiếu mẫu; nếu cần đọc tuần tự thì chọn phương pháp phù hợp từ đầu |
| Bỏ tuần đầu hoặc gộp giai đoạn tăng tải sau khi thấy số liệu | Chọn dữ liệu có lợi hoặc trộn phiên bản can thiệp làm thay đổi câu hỏi đánh giá | Ghi trước khoảng dữ liệu được dùng, phiên bản và quy tắc tăng tải; thay đổi ngoài kế hoạch phải được ghi rõ và cân nhắc thử nghiệm xác nhận |

## Bài thực hành

Các bài dưới đây độc lập; toàn bộ số liệu là giả định học tập. Yêu cầu mẫu được coi là đầu vào đã tính đúng cho thiết kế từng bài, không cần tính lại công suất.

### Bài 1. Tách đúng các thành phần của lịch

Có 1.200 tài khoản mới đủ điều kiện/ngày; cấp 50% vào thử nghiệm, chia A/B 50/50. Cần 3.600 tài khoản mỗi nhánh, tuyển tối thiểu bảy ngày và **không** yêu cầu làm tròn tuần. Chỉ số có cửa sổ ba ngày từ phân nhánh, độ trễ một ngày; không tăng tải, lưu lượng giữ nguyên.

**Đầu ra:** bảng gồm lưu lượng vào thử nghiệm, lưu lượng từng nhánh, ngày đạt mẫu, ngày ngừng tuyển và ngày khóa dữ liệu tính từ bắt đầu tuyển; giải thích vì sao ngày đạt mẫu chưa phải ngày đọc kết quả.

### Bài 2. Lập lịch cho trải nghiệm tạo báo cáo

**Đầu vào:**

Một thử nghiệm trên trải nghiệm tạo báo cáo có các dữ kiện giả định sau:

- Đơn vị ngẫu nhiên hóa là tài khoản; chỉ xét tài khoản mới đủ điều kiện, chưa từng được tuyển vào thử nghiệm này.
- Có 2.000 tài khoản mới đủ điều kiện mỗi ngày.
- 50% được đưa vào thử nghiệm, chia đều A/B.
- Yêu cầu đã tính là 10.000 tài khoản mỗi nhánh.
- Hành vi có nhịp tuần. Kế hoạch cần ít nhất 14 ngày tuyển và các tuần trọn vẹn, bắt đầu ở ranh giới tuần.
- Chỉ số là tỷ lệ tạo báo cáo đầu tiên trong 14 × 24 giờ từ lúc phân nhánh.
- Độ trễ dữ liệu là hai ngày sau khi cửa sổ cuối kết thúc.
- Không có giai đoạn tăng tải trong phạm vi tính toán này.

**Đầu ra:** trả lời đủ năm ý sau bằng phép tính và giải thích ngắn:

1. Mỗi ngày có bao nhiêu tài khoản vào thử nghiệm và vào mỗi nhánh?
2. Cần bao nhiêu ngày để đạt mẫu? Sau khi áp dụng ranh giới tuần, tuyển trong bao lâu?
3. Bao lâu kể từ bắt đầu tuyển chính thức thì có thể khóa dữ liệu?
4. Tại ngày ngừng tuyển, có nên gán các tài khoản mới chưa tạo báo cáo là không chuyển đổi ngay không?
5. Nếu lưu lượng vào thử nghiệm giảm còn một nửa dự kiến, lịch cơ sở mới là gì, giữ nguyên các ràng buộc khác?

### Bài 3. Phát hiện nhánh nhỏ chưa đủ mẫu

**Đầu vào:** 800 tài khoản mới đủ điều kiện/ngày; cấp 50% vào thử nghiệm, chia A/B 70/30. Thiết kế phân bổ này đã có yêu cầu riêng là `n_A = 1.400`, `n_B = 1.200`. Tuyển tối thiểu bảy ngày, làm tròn tuần đầy đủ từ thứ Hai; `W = 5`, `L = 1`, không tăng tải, lưu lượng không đổi.

**Đầu ra:** tính thời gian đạt mẫu từng nhánh, lịch tuyển và khóa. Kiểm tra đề xuất “ngày bảy có tổng 2.800 tài khoản, lớn hơn yêu cầu tổng 2.600 nên dừng”; nêu cách xử lý nếu B đột ngột không nhận được bất kỳ tài khoản nào dù được cấu hình nhận 30%.

### Bài 4. Thiết kế phương án trước một hạn chót

**Đầu vào:** thứ Hai đến thứ Sáu mỗi ngày có 1.000 tài khoản mới đủ điều kiện, thứ Bảy và Chủ nhật mỗi ngày có 250; không trùng người giữa các ngày. Cấp 60% cho thử nghiệm, chia đều A/B, cần 5.000 tài khoản mỗi nhánh. Bắt đầu 00:00 thứ Hai UTC, tuyển ít nhất 14 ngày và theo tuần trọn vẹn. Chỉ số có `W = 7`, `L = 2`; không tăng tải, dự báo lặp lại hằng tuần. Nhóm cần dữ liệu khóa chậm nhất sau 35 ngày.

**Đầu ra:** viết một kế hoạch ngắn gồm số tuyển kỳ vọng từng nhánh/tuần, lịch tuyển và khóa cơ sở, kiểm tra khả thi theo hạn 35 ngày, một phương án thay đổi trước khi chạy và quy tắc nếu hết thời gian vẫn thiếu mẫu. Không dùng kết quả hiệu quả để chọn ngày dừng.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** Vào thử nghiệm `1.200 × 50% = 600` tài khoản/ngày, mỗi nhánh `300`. Đạt mẫu sau `3.600/300 = 12` ngày; tuyển `max(12, 7) = 12` ngày, không làm tròn tuần theo đề. Khóa sớm nhất sau `12 + 3 + 1 = 16` ngày nếu dữ liệu hợp lệ. Ngày 12 mới kết thúc tuyển; cohort cuối chưa có kết quả ba ngày và dữ liệu cũng chưa qua độ trễ một ngày.

**Bài 2.**

1. Vào thử nghiệm: `2.000 × 50% = 1.000 tài khoản/ngày`. Mỗi nhánh có `500 tài khoản/ngày` vì chỉ chia đôi phần đã được cấp.
2. Đạt mẫu: `10.000 / 500 = 20 ngày`. Thời gian cơ sở là `max(20, 14) = 20 ngày`; làm tròn lên tuần đầy đủ thành `21 ngày tuyển` để đáp ứng ranh giới đã chốt.
3. Thời gian tới khóa dữ liệu: `21 + 14 + 2 = 37 ngày`; phải cộng cửa sổ của cohort cuối và độ trễ xử lý.
4. Không. Tài khoản vào cuối phải có đủ cửa sổ 14 ngày theo thiết kế. Gán thất bại sớm sẽ trộn kết quả đã trưởng thành với kết quả chưa trưởng thành.
5. Khi tổng lưu lượng vào thử nghiệm còn 500 tài khoản/ngày, mỗi nhánh có 250 tài khoản/ngày. Cần `10.000 / 250 = 40 ngày` đạt mẫu, làm tròn lên thành `42 ngày tuyển`; khóa dữ liệu sau `42 + 14 + 2 = 58 ngày`. Giảm lưu lượng làm tăng thời gian tuyển, không làm thay đổi cửa sổ hành vi của từng người.

**Bài 3.** Vào thử nghiệm 400 tài khoản/ngày, A nhận 280 và B nhận 120. A cần `1.400/280 = 5` ngày, B cần `1.200/120 = 10` ngày. Lấy nhánh chậm hơn rồi áp dụng chu kỳ: `max(10, 7) = 10`, làm tròn thành 14 ngày tuyển; khóa sau `14 + 5 + 1 = 20` ngày. Ngày bảy A kỳ vọng có 1.960, B có 840; tổng 2.800 không bù được 360 còn thiếu ở B. Nếu B nhận bằng không trái cấu hình thì phải kiểm tra phân nhánh, điều kiện đủ và ghi sự kiện; không chia cho tốc độ bằng không hoặc tuyên bố chỉ cần kéo dài lịch.

**Bài 4.** Mỗi nhánh nhận `1.000 × 60% × 50% = 300` tài khoản/ngày thường và `250 × 60% × 50% = 75` vào mỗi ngày cuối tuần. Một tuần là `5 × 300 + 2 × 75 = 1.650` tài khoản/nhánh. Sau ba tuần chỉ có 4.950, sau bốn tuần có 6.600; phải tuyển 28 ngày, khóa sau `28 + 7 + 2 = 37` ngày. Hạn 35 ngày chỉ cho tối đa 26 ngày tuyển, tức 21 ngày theo ranh giới tuần; còn thiếu 50 tài khoản mỗi nhánh ngay cả theo dự báo. Phương án hợp lý là chốt lại mốc khóa tối thiểu ngày 37 và dự phòng lưu lượng thấp **trước khi chạy**, hoặc không chọn A/B cho hạn hiện tại và dùng bằng chứng khác cho một quyết định có phạm vi hẹp hơn. Nếu buộc giữ ngày 35, không được ghi kế hoạch ban đầu là đã đáp ứng. Mẫu thực tế vẫn phải kiểm tra; khi đến giới hạn tuyển đã chốt mà thiếu mẫu, ngừng theo quy tắc, chờ trưởng thành và báo giới hạn độ chính xác, không gia hạn tới khi kết quả đẹp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một thử nghiệm đã đạt mẫu trong ba ngày vẫn có thể chưa sẵn sàng để đọc kết quả?
2. Trong công thức thời gian khóa, `W` khác `L` ở điểm nào? Tăng lưu lượng có rút ngắn cả hai không?
3. Bao phủ hai tuần đầy đủ có bảo đảm kết quả áp dụng được cho cả năm không? Vì sao?
4. Khác biệt nào khiến gia hạn vì thiếu số tuyển theo quy tắc định trước không giống gia hạn vì p-value gần ngưỡng?
5. Tại sao tắt biến thể ngay khi ngừng tuyển có thể làm hỏng phép đo, dù không có thêm người mới?
6. Dừng vì sự cố an toàn có cho phép tuyên bố nhánh còn lại thắng không? Cần ghi nhận gì?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Đạt mẫu chỉ đáp ứng lượng thông tin theo giả định thiết kế, chưa bảo đảm cơ cấu ngày phù hợp hoặc cohort cuối đủ cửa sổ. Cần kiểm tra đồng thời chu kỳ, độ trưởng thành và chất lượng dữ liệu.
2. `W` là thời gian để hành vi đích của từng đơn vị có cơ hội xảy ra theo định nghĩa chỉ số; `L` là độ trễ dữ liệu sau quan sát. Tăng lưu lượng chủ yếu rút thời gian tuyển, không tự rút cửa sổ hành vi hay độ trễ hệ thống.
3. Không. Hai tuần có thể bao phủ ngày thường và cuối tuần nhưng không bao phủ mọi mùa vụ, kỳ nghỉ, chiến dịch hay biến động người dùng. Phạm vi kết luận phải phù hợp bối cảnh đã quan sát.
4. Quy tắc tiến độ được xác định trước, chỉ dùng số tuyển và điều kiện hợp lệ, không chọn thời điểm theo tác động quan sát. Gia hạn vì p-value là dừng phụ thuộc kết quả và có thể phá kiểm soát sai lầm của thiết kế cố định.
5. Người vào sát mốc cuối vẫn đang trong cửa sổ đo; tắt can thiệp thay đổi trải nghiệm họ nhận và câu hỏi tác động đang đánh giá. Phải quy định trải nghiệm trong giai đoạn chờ trước khi chạy.
6. Không. Dừng an toàn bảo vệ người dùng, không thay cho phân tích đã thiết kế. Ghi thời điểm, điều kiện kích hoạt, thay đổi trải nghiệm, phạm vi dữ liệu bị ảnh hưởng và giới hạn kết luận để quyết định có cần thử nghiệm xác nhận.

</details>

## Checklist trước khi xuất bản

Áp dụng cho bản kế hoạch thử nghiệm trước khi chia sẻ lịch cam kết với nhóm sản phẩm:

- [ ] Nêu quyết định sản phẩm, hành vi đích và phạm vi người dùng mà kết luận dự kiến áp dụng.
- [ ] Ghi đơn vị ngẫu nhiên hóa, đơn vị phân tích và điều kiện đủ trước can thiệp; không đếm lặp phiên thành tài khoản.
- [ ] Ghi chỉ số chính, mốc bắt đầu cửa sổ, `W` và quy tắc xử lý đơn vị chưa trưởng thành.
- [ ] Có yêu cầu mẫu cho từng nhánh cùng mức nền, MDE, giả định công suất, mức ý nghĩa và phương pháp phân tích đã chọn.
- [ ] Tách tỷ lệ cấp lưu lượng khỏi tỷ lệ chia nhánh; tính số đơn vị mới từng nhánh và kiểm tra nhánh chậm hơn.
- [ ] Dự báo theo cơ cấu ngày phù hợp, có kịch bản lưu lượng thấp và kiểm tra nguy cơ cạn tập đủ điều kiện.
- [ ] Giải thích chu kỳ tối thiểu và ranh giới lịch; ghi timestamp bắt đầu, ngừng tuyển cùng múi giờ, không chỉ ghi “hai tuần”.
- [ ] Phân biệt ngày ngừng tuyển, kết thúc quan sát, khóa dữ liệu và mốc ra quyết định; cộng đúng `W` và `L`.
- [ ] Chốt dữ liệu giai đoạn tăng tải có được dùng không và trải nghiệm của người đã phân nhánh trong thời gian chờ.
- [ ] Có quy tắc dừng hoặc gia hạn theo thiết kế, giới hạn tuyển tối đa và cách báo khi thiếu mẫu; không dựa vào mức tăng hay p-value để đổi lịch của thiết kế cố định.
- [ ] Có người theo dõi chất lượng, lệch phân bổ và chỉ số an toàn; ghi hành động cụ thể khi dữ liệu hỏng hoặc biến thể gây hại, không coi chờ thêm là cách sửa.
- [ ] Đối chiếu mốc khóa với hạn quyết định và phụ thuộc trên lộ trình; không cam kết kết quả trước khi cohort cuối trưởng thành và dữ liệu hợp lệ.

## Kết luận

Thời gian chạy A/B phải được xây từ số đơn vị đủ điều kiện thực sự, yêu cầu mẫu, chu kỳ hành vi và cửa sổ kết quả. Khi báo lịch cho nhóm sản phẩm, hãy tách rõ ngày ngừng tuyển và ngày có dữ liệu trưởng thành để ra quyết định.

Nếu những ràng buộc đó không vừa thời hạn, cần sửa câu hỏi hoặc thiết kế trước khi chạy. Một lịch ngắn nhưng không thể trả lời giả thuyết sẽ không làm quá trình phát triển sản phẩm nhanh hơn.

## Tài liệu tham khảo

- [Microsoft Research — External Validity of Online Experiments: Can We Predict the Future?](https://www.microsoft.com/en-us/research/articles/external-validity-of-online-experiments-can-we-predict-the-future/): Tra cứu tác động của ngày trong tuần, biến động tác động theo thời gian và giới hạn khi suy rộng kết quả sang tương lai; không coi một tuần hay hai tuần là bảo đảm phổ quát.
- [Microsoft Research — Patterns of Trustworthy Experimentation: During-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/): Tra cứu theo dõi chất lượng, lệch tỷ lệ mẫu, chỉ số bảo vệ và yêu cầu xử lý việc đọc kết quả nhiều lần khi thử nghiệm đang chạy.
- [Optimizely Analytics — Estimate experiment duration with the Sample Size Calculator](https://docs.optimizely.com/analytics/docs/estimate-experiment-duration-with-the-sample-size-calculator): Tra cứu cách nối lưu lượng đối tượng, chỉ số chính, phân bổ và giả định thống kê với dự báo thời gian; cấu hình của công cụ không thay thế thiết kế riêng của nhóm.
- [NIST/SEMATECH — Sample sizes required, mục 7.2.4.2](https://www.itl.nist.gov/div898/handbook/prc/section2/prc242.htm): Tra cứu quan hệ giữa mức thay đổi muốn phát hiện, mức ý nghĩa, công suất và mẫu cho kiểm định một tỷ lệ; không lấy nguyên công thức một tỷ lệ này áp thẳng cho A/B hai nhánh độc lập.
